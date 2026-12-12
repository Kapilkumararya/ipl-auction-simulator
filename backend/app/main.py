from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import async_session_factory
from app.modules.auction.manager import AuctionManager
from app.modules.auction.router import router as auction_router
from app.modules.auth.router import router as auth_router
from app.modules.matchsim.router import router as matchsim_router
from app.modules.rooms.router import router as rooms_router
from app.modules.teams.router import router as teams_router


def create_app(
    session_factory=async_session_factory,
    tick_interval_seconds: float = 1.0,
    host_grace_seconds: float | None = None,
    offline_grace_seconds: float | None = None,
    result_pause_seconds: float | None = None,
) -> FastAPI:
    """Create and configure the FastAPI modular monolith application."""

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        app_instance.state.auction_manager = AuctionManager(
            session_factory=session_factory,
            tick_interval_seconds=tick_interval_seconds,
            host_grace_seconds=host_grace_seconds,
            offline_grace_seconds=offline_grace_seconds,
            result_pause_seconds=result_pause_seconds,
        )
        try:
            yield
        finally:
            app_instance.state.auction_manager.shutdown()

    application = FastAPI(
        title="IPL Auction Simulator API",
        version="1.0.0",
        description="Real-time multiplayer IPL Auction Simulator backend",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(auth_router)
    application.include_router(rooms_router)
    application.include_router(teams_router)
    application.include_router(matchsim_router)
    application.include_router(auction_router)

    @application.get("/api/health", tags=["health"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return application


app = create_app()
