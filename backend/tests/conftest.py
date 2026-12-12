from pathlib import Path

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import Base, create_engine_from_url, get_db
from app.main import create_app
from app.modules.players.csv_loader import load_catalog_from_csv


@pytest_asyncio.fixture
async def db_session_factory(tmp_path: Path):
    db_file = tmp_path / "test_auction.db"
    engine = create_engine_from_url(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    try:
        yield session_factory
    finally:
        await engine.dispose()


@pytest.fixture
def sample_csv_paths(tmp_path: Path) -> tuple[Path, Path]:
    sets_csv = tmp_path / "sets.csv"
    players_csv = tmp_path / "players.csv"
    sets_csv.write_text(
        "name,set_order,base_price,bid_timer_seconds\n"
        "Marquee Set 1,1,200,5\n"
        "Uncapped Set 1,2,20,\n",
        encoding="utf-8",
    )
    players_csv.write_text(
        "name,role,country,is_overseas,set_name,base_price_override,sim_stats\n"
        'Virat Kohli,BAT,India,false,Marquee Set 1,,"{""bat"":96,""bowl"":15}"\n'
        'Pat Cummins,BOWL,Australia,true,Marquee Set 1,250,"{""bat"":58,""bowl"":91}"\n'
        'Abhishek Sharma,AR,India,false,Uncapped Set 1,50,"{""bat"":85,""bowl"":55}"\n'
        'Ashutosh Sharma,BAT,India,false,Uncapped Set 1,,"{""bat"":79,""bowl"":15}"\n',
        encoding="utf-8",
    )
    return sets_csv, players_csv


@pytest.fixture
def test_app(db_session_factory):
    app = create_app(
        session_factory=db_session_factory,
        tick_interval_seconds=0.05,
        host_grace_seconds=0.15,
        offline_grace_seconds=0.15,
        result_pause_seconds=0,
    )

    async def override_get_db():
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    return app


@pytest.fixture
def client(test_app):
    with TestClient(test_app) as c:
        yield c


async def seed_sample_catalog(session_factory, sets_path: Path, players_path: Path):
    async with session_factory() as session:
        await load_catalog_from_csv(session, sets_path, players_path)
