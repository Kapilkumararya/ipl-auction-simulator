import argparse
import asyncio
import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_factory
from app.modules.matchsim.models import MatchSim, MatchSimLineup
from app.modules.players.models import AuctionSet, Player
from app.modules.players.schemas import PlayerRowSchema, SetRowSchema
from app.modules.rooms.models import Room, RoomParticipant, RoomPlayer
from app.modules.teams.models import Team, TeamPlayer


class CsvCatalogValidationError(ValueError):
    """Raised when sets or players input files fail schema or referential validation."""


@dataclass
class CsvImportResult:
    sets_created: int
    sets_updated: int
    players_created: int
    players_updated: int


def _read_tabular_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"Catalog file not found: {path}")

    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        wb = load_workbook(path, data_only=True, read_only=True)
        try:
            ws = wb.active
            rows_iter = ws.iter_rows(values_only=True)
            header_row = next(rows_iter, None)
            if not header_row:
                raise CsvCatalogValidationError(f"Workbook is empty: {path}")
            headers = [str(h).strip() if h is not None else "" for h in header_row]
            records: list[dict[str, Any]] = []
            for row in rows_iter:
                if all(cell is None or str(cell).strip() == "" for cell in row):
                    continue
                records.append(dict(zip(headers, row)))
            return records
        finally:
            wb.close()

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise CsvCatalogValidationError(f"CSV file is empty or missing header: {path}")
        return list(reader)


async def load_catalog_from_csv(
    session: AsyncSession,
    sets_path: Path | str,
    players_path: Path | str,
    *,
    override: bool = False,
) -> CsvImportResult:
    """Validate and import sets (.csv/.xlsx) then players (.csv/.xlsx) into the database."""
    sets_file = Path(sets_path)
    players_file = Path(players_path)

    raw_sets = _read_tabular_rows(sets_file)
    raw_players = _read_tabular_rows(players_file)

    validated_sets: list[SetRowSchema] = []
    seen_set_names: set[str] = set()
    seen_set_codes: set[str] = set()
    seen_set_orders: set[int] = set()

    for idx, row in enumerate(raw_sets, start=2):
        try:
            parsed = SetRowSchema.model_validate(row)
        except Exception as exc:
            raise CsvCatalogValidationError(f"{sets_file.name} row {idx}: {exc}") from exc
        if parsed.name in seen_set_names:
            raise CsvCatalogValidationError(
                f"{sets_file.name} row {idx}: duplicate set name '{parsed.name}'"
            )
        if parsed.set_order in seen_set_orders:
            raise CsvCatalogValidationError(
                f"{sets_file.name} row {idx}: duplicate set_order '{parsed.set_order}'"
            )
        if parsed.code:
            if parsed.code in seen_set_codes:
                raise CsvCatalogValidationError(
                    f"{sets_file.name} row {idx}: duplicate set code '{parsed.code}'"
                )
            seen_set_codes.add(parsed.code)
        seen_set_names.add(parsed.name)
        seen_set_orders.add(parsed.set_order)
        validated_sets.append(parsed)

    existing_sets_by_name: dict[str, AuctionSet] = {}
    existing_sets_by_code: dict[str, AuctionSet] = {}
    if not override:
        existing_sets_res = await session.execute(select(AuctionSet))
        for s in existing_sets_res.scalars().all():
            existing_sets_by_name[s.name] = s
            if s.code:
                existing_sets_by_code[s.code.upper()] = s

    valid_set_refs = (
        seen_set_names
        | seen_set_codes
        | set(existing_sets_by_name.keys())
        | set(existing_sets_by_code.keys())
    )

    validated_players: list[PlayerRowSchema] = []
    seen_player_names: set[str] = set()
    seen_external_ids: set[str] = set()

    for idx, row in enumerate(raw_players, start=2):
        try:
            parsed = PlayerRowSchema.model_validate(row)
        except Exception as exc:
            raise CsvCatalogValidationError(f"{players_file.name} row {idx}: {exc}") from exc
        if parsed.name in seen_player_names:
            raise CsvCatalogValidationError(
                f"{players_file.name} row {idx}: duplicate player name '{parsed.name}'"
            )
        if parsed.external_id:
            if parsed.external_id in seen_external_ids:
                raise CsvCatalogValidationError(
                    f"{players_file.name} row {idx}: duplicate player_id '{parsed.external_id}'"
                )
            seen_external_ids.add(parsed.external_id)
        if parsed.set_ref not in valid_set_refs and parsed.set_ref.upper() not in valid_set_refs:
            raise CsvCatalogValidationError(
                f"{players_file.name} row {idx}: unknown set_name '{parsed.set_ref}'"
            )
        seen_player_names.add(parsed.name)
        validated_players.append(parsed)

    if override:
        # Clear dependent mock room/team snapshots while keeping registered users intact
        await session.execute(delete(MatchSimLineup))
        await session.execute(delete(MatchSim))
        await session.execute(delete(TeamPlayer))
        await session.execute(delete(Team))
        await session.execute(delete(RoomPlayer))
        await session.execute(delete(RoomParticipant))
        await session.execute(delete(Room))
        await session.execute(delete(Player))
        await session.execute(delete(AuctionSet))
        await session.flush()

    sets_created = 0
    sets_updated = 0
    players_created = 0
    players_updated = 0

    # Temporarily clear set_order on existing sets being updated to avoid unique collisions on swaps
    updating_names = {s.name for s in validated_sets if s.name in existing_sets_by_name}
    if updating_names:
        for idx, name in enumerate(updating_names, start=1):
            existing_sets_by_name[name].set_order = -idx
        await session.flush()

    for s in validated_sets:
        existing_set = existing_sets_by_name.get(s.name)
        if existing_set is None and s.code:
            existing_set = existing_sets_by_code.get(s.code)
        if existing_set is None:
            new_set = AuctionSet(
                name=s.name,
                code=s.code,
                set_order=s.set_order,
                base_price=s.base_price,
                bid_timer_seconds=s.bid_timer_seconds,
            )
            session.add(new_set)
            await session.flush()
            existing_sets_by_name[s.name] = new_set
            if s.code:
                existing_sets_by_code[s.code] = new_set
            sets_created += 1
        else:
            existing_set.name = s.name
            existing_set.code = s.code
            existing_set.set_order = s.set_order
            existing_set.base_price = s.base_price
            existing_set.bid_timer_seconds = s.bid_timer_seconds
            existing_sets_by_name[s.name] = existing_set
            if s.code:
                existing_sets_by_code[s.code] = existing_set
            sets_updated += 1

    await session.flush()

    existing_players_by_name: dict[str, Player] = {}
    if not override:
        existing_players_res = await session.execute(select(Player))
        existing_players_by_name = {
            p.name: p for p in existing_players_res.scalars().all()
        }

    for p in validated_players:
        target_set = (
            existing_sets_by_name.get(p.set_ref)
            or existing_sets_by_code.get(p.set_ref.upper())
        )
        assert target_set is not None

        override_price = (
            p.base_price_lakhs
            if p.base_price_lakhs is not None and p.base_price_lakhs != target_set.base_price
            else None
        )

        existing_player = existing_players_by_name.get(p.name)
        if existing_player is None:
            new_player = Player(
                external_id=p.external_id,
                name=p.name,
                role=p.role,
                country=p.country,
                is_overseas=p.is_overseas,
                set_id=target_set.id,
                base_price_override=override_price,
                ovr=p.ovr,
                batting_position=p.batting_position,
                game_order=p.game_order,
                sim_stats=p.sim_stats,
            )
            session.add(new_player)
            existing_players_by_name[p.name] = new_player
            players_created += 1
        else:
            existing_player.external_id = p.external_id
            existing_player.role = p.role
            existing_player.country = p.country
            existing_player.is_overseas = p.is_overseas
            existing_player.set_id = target_set.id
            existing_player.base_price_override = override_price
            existing_player.ovr = p.ovr
            existing_player.batting_position = p.batting_position
            existing_player.game_order = p.game_order
            existing_player.sim_stats = p.sim_stats
            players_updated += 1

    await session.commit()
    return CsvImportResult(
        sets_created=sets_created,
        sets_updated=sets_updated,
        players_created=players_created,
        players_updated=players_updated,
    )


async def _main(sets_path: str, players_path: str, override: bool) -> None:
    async with async_session_factory() as session:
        result = await load_catalog_from_csv(
            session, sets_path, players_path, override=override
        )
        print(
            f"Catalog sync complete: "
            f"sets(created={result.sets_created}, updated={result.sets_updated}), "
            f"players(created={result.players_created}, updated={result.players_updated})"
        )


def cli() -> None:
    parser = argparse.ArgumentParser(
        description="Import sets (.xlsx/.csv) and players (.csv/.xlsx) into IPL Auction DB"
    )
    parser.add_argument(
        "--sets",
        default="data/auction_sets_with_codes.xlsx",
        help="Path to sets file (.xlsx or .csv)",
    )
    parser.add_argument(
        "--players",
        default="data/IPL_2027_Game_Ready_Final.csv",
        help="Path to players file (.csv or .xlsx)",
    )
    parser.add_argument(
        "--override",
        action="store_true",
        help="Replace previous catalog and mock room/team snapshots while keeping user accounts",
    )
    args = parser.parse_args()
    asyncio.run(_main(args.sets, args.players, args.override))


if __name__ == "__main__":
    cli()
