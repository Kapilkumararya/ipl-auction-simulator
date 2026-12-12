import argparse
import asyncio
import csv
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_factory
from app.modules.players.models import AuctionSet, Player
from app.modules.players.schemas import PlayerRowSchema, SetRowSchema


class CsvCatalogValidationError(ValueError):
    """Raised when sets.csv or players.csv fails schema or referential validation."""


@dataclass
class CsvImportResult:
    sets_created: int
    sets_updated: int
    players_created: int
    players_updated: int


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise CsvCatalogValidationError(f"CSV file is empty or missing header: {path}")
        return list(reader)


async def load_catalog_from_csv(
    session: AsyncSession,
    sets_path: Path | str,
    players_path: Path | str,
) -> CsvImportResult:
    """Validate and idempotently upsert sets.csv then players.csv into PostgreSQL."""
    sets_file = Path(sets_path)
    players_file = Path(players_path)

    raw_sets = _read_csv_rows(sets_file)
    raw_players = _read_csv_rows(players_file)

    validated_sets: list[SetRowSchema] = []
    seen_set_names: set[str] = set()
    seen_set_orders: set[int] = set()

    for idx, row in enumerate(raw_sets, start=2):
        try:
            parsed = SetRowSchema.model_validate(row)
        except Exception as exc:
            raise CsvCatalogValidationError(f"sets.csv row {idx}: {exc}") from exc
        if parsed.name in seen_set_names:
            raise CsvCatalogValidationError(f"sets.csv row {idx}: duplicate set name '{parsed.name}'")
        if parsed.set_order in seen_set_orders:
            raise CsvCatalogValidationError(
                f"sets.csv row {idx}: duplicate set_order '{parsed.set_order}'"
            )
        seen_set_names.add(parsed.name)
        seen_set_orders.add(parsed.set_order)
        validated_sets.append(parsed)

    validated_players: list[PlayerRowSchema] = []
    seen_player_names: set[str] = set()

    # Also allow referencing sets already stored in DB alongside sets.csv
    existing_sets_res = await session.execute(select(AuctionSet))
    existing_sets_by_name: dict[str, AuctionSet] = {
        s.name: s for s in existing_sets_res.scalars().all()
    }
    valid_set_names = seen_set_names | set(existing_sets_by_name.keys())

    for idx, row in enumerate(raw_players, start=2):
        try:
            parsed = PlayerRowSchema.model_validate(row)
        except Exception as exc:
            raise CsvCatalogValidationError(f"players.csv row {idx}: {exc}") from exc
        if parsed.name in seen_player_names:
            raise CsvCatalogValidationError(
                f"players.csv row {idx}: duplicate player name '{parsed.name}'"
            )
        if parsed.set_name not in valid_set_names:
            raise CsvCatalogValidationError(
                f"players.csv row {idx}: unknown set_name '{parsed.set_name}'"
            )
        seen_player_names.add(parsed.name)
        validated_players.append(parsed)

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

    # Upsert sets first inside transaction
    for s in validated_sets:
        existing_set = existing_sets_by_name.get(s.name)
        if existing_set is None:
            new_set = AuctionSet(
                name=s.name,
                set_order=s.set_order,
                base_price=s.base_price,
                bid_timer_seconds=s.bid_timer_seconds,
            )
            session.add(new_set)
            await session.flush()
            existing_sets_by_name[s.name] = new_set
            sets_created += 1
        else:
            existing_set.set_order = s.set_order
            existing_set.base_price = s.base_price
            existing_set.bid_timer_seconds = s.bid_timer_seconds
            sets_updated += 1

    await session.flush()

    existing_players_res = await session.execute(select(Player))
    existing_players_by_name: dict[str, Player] = {
        p.name: p for p in existing_players_res.scalars().all()
    }

    for p in validated_players:
        target_set = existing_sets_by_name[p.set_name]
        existing_player = existing_players_by_name.get(p.name)
        if existing_player is None:
            new_player = Player(
                name=p.name,
                role=p.role,
                country=p.country,
                is_overseas=p.is_overseas,
                set_id=target_set.id,
                base_price_override=p.base_price_override,
                sim_stats=p.sim_stats,
            )
            session.add(new_player)
            existing_players_by_name[p.name] = new_player
            players_created += 1
        else:
            existing_player.role = p.role
            existing_player.country = p.country
            existing_player.is_overseas = p.is_overseas
            existing_player.set_id = target_set.id
            existing_player.base_price_override = p.base_price_override
            existing_player.sim_stats = p.sim_stats
            players_updated += 1

    await session.commit()
    return CsvImportResult(
        sets_created=sets_created,
        sets_updated=sets_updated,
        players_created=players_created,
        players_updated=players_updated,
    )


async def _main(sets_path: str, players_path: str) -> None:
    async with async_session_factory() as session:
        result = await load_catalog_from_csv(session, sets_path, players_path)
        print(
            f"Catalog sync complete: "
            f"sets(created={result.sets_created}, updated={result.sets_updated}), "
            f"players(created={result.players_created}, updated={result.players_updated})"
        )


def cli() -> None:
    parser = argparse.ArgumentParser(description="Import sets.csv and players.csv into IPL Auction DB")
    parser.add_argument("--sets", default="data/sets.csv", help="Path to sets.csv")
    parser.add_argument("--players", default="data/players.csv", help="Path to players.csv")
    args = parser.parse_args()
    asyncio.run(_main(args.sets, args.players))


if __name__ == "__main__":
    cli()
