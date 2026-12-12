# IPL Auction Simulator

Real-time multiplayer IPL Auction Simulator built with a **FastAPI** modular monolith backend, **PostgreSQL + Async SQLAlchemy + Alembic**, and a **React + Vite** frontend.

## Architecture

- **`/backend`**: FastAPI modular monolith (`auth`, `players`, `rooms`, `auction`, `teams`), running on a single async Uvicorn worker (`--workers 1`) so all WebSockets share the in-memory `AuctionManager`.
- **`/frontend`**: React + Vite client with REST API integration and `useAuctionSocket` WebSocket hook with auto-reconnect and snapshot recovery.
- **Database**: 3 isolated layers across 8 tables:
  1. Master Catalog: `auction_sets`, `players` (with nullable `sim_stats` JSONB for future Match Simulator v2)
  2. Live Room State: `rooms`, `room_participants`, `room_players`
  3. Long-Term History: `users`, `teams`, `team_players`

All currency values are stored as integer **Lakhs** (e.g., `200` = ₹2 Cr, `20` = ₹20 L).

## Quick Start (PostgreSQL 16)

1. **Start PostgreSQL**:
   ```bash
   docker compose up -d
   ```

2. **Configure Backend**:
   ```bash
   cd backend
   copy .env.example .env
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   alembic upgrade head
   python -m app.modules.players.csv_loader --sets data/sets.csv --players data/players.csv
   uvicorn app.main:app --workers 1 --host 0.0.0.0 --port 8000
   ```

3. **Start Frontend**:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

Open `http://localhost:5173`.

## Running Tests

```bash
cd backend
.venv\Scripts\python -m pytest -v
```
