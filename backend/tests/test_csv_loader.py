from pathlib import Path

import pytest
from sqlalchemy import select

from app.modules.players.csv_loader import CsvCatalogValidationError, load_catalog_from_csv
from app.modules.players.models import AuctionSet, Player


@pytest.mark.asyncio
async def test_csv_loader_idempotent_upsert_and_order_swap(db_session_factory, tmp_path: Path):
    sets_csv = tmp_path / "sets.csv"
    players_csv = tmp_path / "players.csv"

    sets_csv.write_text(
        "name,set_order,base_price,bid_timer_seconds\n"
        "Marquee Set 1,1,200,25\n"
        "Uncapped Set 1,2,20,\n",
        encoding="utf-8",
    )
    players_csv.write_text(
        "name,role,country,is_overseas,set_name,base_price_override,sim_stats\n"
        'Virat Kohli,BAT,India,false,Marquee Set 1,,"{""bat"":96}"\n'
        'Ashutosh Sharma,BAT,India,false,Uncapped Set 1,,\n',
        encoding="utf-8",
    )

    async with db_session_factory() as session:
        res1 = await load_catalog_from_csv(session, sets_csv, players_csv)
    assert res1.sets_created == 2
    assert res1.sets_updated == 0
    assert res1.players_created == 2
    assert res1.players_updated == 0

    # Second run with swapped set orders and updated base price
    sets_csv.write_text(
        "name,set_order,base_price,bid_timer_seconds\n"
        "Marquee Set 1,2,250,20\n"
        "Uncapped Set 1,1,20,15\n",
        encoding="utf-8",
    )
    async with db_session_factory() as session:
        res2 = await load_catalog_from_csv(session, sets_csv, players_csv)
    assert res2.sets_created == 0
    assert res2.sets_updated == 2
    assert res2.players_created == 0
    assert res2.players_updated == 2

    async with db_session_factory() as session:
        sets = (await session.execute(select(AuctionSet).order_by(AuctionSet.set_order))).scalars().all()
        players = (await session.execute(select(Player))).scalars().all()

    assert [(s.name, s.set_order, s.base_price) for s in sets] == [
        ("Uncapped Set 1", 1, 20),
        ("Marquee Set 1", 2, 250),
    ]
    assert len(players) == 2


@pytest.mark.asyncio
async def test_csv_loader_rejects_invalid_rows_before_writing(db_session_factory, tmp_path: Path):
    sets_csv = tmp_path / "sets.csv"
    players_csv = tmp_path / "players.csv"

    sets_csv.write_text(
        "name,set_order,base_price,bid_timer_seconds\n"
        "Marquee Set 1,1,200,20\n",
        encoding="utf-8",
    )

    # 1) Unknown set_name
    players_csv.write_text(
        "name,role,country,is_overseas,set_name,base_price_override,sim_stats\n"
        "Virat Kohli,BAT,India,false,Missing Set,,\n",
        encoding="utf-8",
    )
    async with db_session_factory() as session:
        with pytest.raises(CsvCatalogValidationError, match="unknown set_name"):
            await load_catalog_from_csv(session, sets_csv, players_csv)

    # 2) Invalid role
    players_csv.write_text(
        "name,role,country,is_overseas,set_name,base_price_override,sim_stats\n"
        "Virat Kohli,COACH,India,false,Marquee Set 1,,\n",
        encoding="utf-8",
    )
    async with db_session_factory() as session:
        with pytest.raises(CsvCatalogValidationError, match="Invalid role"):
            await load_catalog_from_csv(session, sets_csv, players_csv)

    # 3) Negative override price
    players_csv.write_text(
        "name,role,country,is_overseas,set_name,base_price_override,sim_stats\n"
        "Virat Kohli,BAT,India,false,Marquee Set 1,-50,\n",
        encoding="utf-8",
    )
    async with db_session_factory() as session:
        with pytest.raises(CsvCatalogValidationError, match="positive"):
            await load_catalog_from_csv(session, sets_csv, players_csv)

    # Confirm DB remained completely clean
    async with db_session_factory() as session:
        assert (await session.execute(select(AuctionSet))).scalars().all() == []
        assert (await session.execute(select(Player))).scalars().all() == []


@pytest.mark.asyncio
async def test_csv_loader_real_2027_xlsx_and_csv_format_with_override(
    db_session_factory, tmp_path: Path
):
    from openpyxl import Workbook

    sets_xlsx = tmp_path / "sets.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "auction_sets"
    ws.append(["id", "name", "set_order", "base_price", "bid_timer_seconds", "game_set_code"])
    ws.append([1, "Marquee 1", 1, 20000000, 30, "M1"])
    ws.append([2, "Capped Batsmen 1", 2, 10000000, 20, "BA1"])
    wb.save(sets_xlsx)

    players_csv = tmp_path / "players_2027.csv"
    players_csv.write_text(
        "name,role,overseas,bat_ovr,bat_pp,bat_mid,bat_death,bowl_ovr,bowl_pp,bowl_mid,bowl_death,ovr,player_id,country,game_set_no,game_set,game_order,base_price,batting_position\n"
        "Virat Kohli,BA,F,94,92,92,86,31,30,30,31,94,IPL27_447,India,1,M1,1,2cr,opener\n"
        "Jasprit Bumrah,B,F,40,30,31,39,97,89,95,98,97,IPL27_378,India,1,M1,2,2cr,\n"
        "Rajat Patidar,BA,F,85,76,84,70,30,30,30,30,85,IPL27_440,India,2,BA1,3,1.5cr,middle order\n",
        encoding="utf-8",
    )

    async with db_session_factory() as session:
        res = await load_catalog_from_csv(session, sets_xlsx, players_csv, override=True)
    assert res.sets_created == 2
    assert res.players_created == 3

    async with db_session_factory() as session:
        sets = (
            await session.execute(select(AuctionSet).order_by(AuctionSet.set_order))
        ).scalars().all()
        players = (
            await session.execute(select(Player).order_by(Player.game_order))
        ).scalars().all()

    assert [(s.name, s.code, s.base_price) for s in sets] == [
        ("Marquee 1", "M1", 200),
        ("Capped Batsmen 1", "BA1", 100),
    ]
    assert players[0].role == "BAT"
    assert players[0].external_id == "IPL27_447"
    assert players[0].ovr == 94
    assert players[0].batting_position == "opener"
    assert players[0].base_price_override is None
    assert players[0].sim_stats["bat_pp"] == 92

    assert players[1].role == "BOWL"
    assert players[2].base_price_override == 150

