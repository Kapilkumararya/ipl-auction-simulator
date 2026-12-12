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
