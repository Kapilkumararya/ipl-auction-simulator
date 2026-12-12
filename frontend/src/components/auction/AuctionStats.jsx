import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronDown } from "lucide-react";
import { roomsApi } from "../../api/client";
import { getRoomPlayers } from "../../api/roomPlayers";
import { MoneyText } from "../ui/MoneyText";
import { RoleBadge } from "../ui/RoleBadge";
import { TeamChip } from "../ui/TeamChip";
import { teamColor } from "../../utils/teams";

const TABS = [
  { id: "upcoming", label: "Upcoming" },
  { id: "sold", label: "Sold" },
  { id: "unsold", label: "Unsold" },
  { id: "board", label: "Leaderboard" },
];

/**
 * Auction Stats: upcoming players by set, every sale, unsold players and a
 * leaderboard. Reads the read-only GET /players endpoint and re-reads it
 * whenever the live feed moves while the panel is open. Sends nothing.
 */
export function AuctionStats({ roomState, bidLog }) {
  const [tab, setTab] = useState("upcoming");
  const [pool, setPool] = useState(null);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  // Set counts from GET /state, used when the player list can't be loaded
  // (for example a backend that hasn't been restarted since the endpoint was added).
  const [fallbackSets, setFallbackSets] = useState(null);
  const tabRefs = useRef({});
  const latestLogId = bidLog[0]?.id;

  useEffect(() => {
    let cancelled = false;
    const t = setTimeout(
      () => {
        getRoomPlayers(roomState.code)
          .then((rows) => {
            if (cancelled) return;
            setPool(rows);
            setError(false);
          })
          .catch(() => {
            if (cancelled) return;
            setError(true);
            roomsApi
              .getState(roomState.code)
              .then((s) => !cancelled && setFallbackSets(s.set_progress ?? []))
              .catch(() => {});
          });
      },
      pool ? 300 : 0
    );
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [roomState.code, latestLogId, attempt]);

  const onBlockId = roomState.current_player?.room_player_id ?? null;
  const participants = roomState.participants;

  const sets = useMemo(() => {
    if (!pool) return [];
    const bySet = new Map();
    pool.forEach((p) => {
      if (!bySet.has(p.set_order)) {
        bySet.set(p.set_order, { order: p.set_order, name: p.set_name, upcoming: [], unsold: [], total: 0, sold: 0 });
      }
      const s = bySet.get(p.set_order);
      s.total += 1;
      if (p.status === "SOLD") s.sold += 1;
      else if (p.status === "UNSOLD") s.unsold.push(p);
      else if (p.room_player_id !== onBlockId) s.upcoming.push(p);
    });
    return [...bySet.values()].sort((a, b) => a.order - b.order);
  }, [pool, onBlockId]);

  // Sales come from the live socket state, which is always current.
  const sold = useMemo(() => {
    const rows = [];
    participants.forEach((p) =>
      p.bought_players.forEach((bp) => rows.push({ ...bp, team_name: p.team_name }))
    );
    return rows.sort((a, b) => b.sold_price - a.sold_price);
  }, [participants]);

  const board = useMemo(
    () =>
      participants
        .map((p) => ({ ...p, spent: roomState.starting_purse - p.remaining_purse }))
        .sort((a, b) => b.players_bought_count - a.players_bought_count || b.spent - a.spent),
    [participants, roomState.starting_purse]
  );

  const upcomingCount = sets.reduce((n, s) => n + s.upcoming.length, 0);
  const unsoldCount = sets.reduce((n, s) => n + s.unsold.length, 0);
  const fbPending = fallbackSets?.reduce((n, s) => n + s.pending, 0);
  const fbUnsold = fallbackSets?.reduce((n, s) => n + s.unsold, 0);
  const counts = {
    upcoming: pool ? upcomingCount : fallbackSets ? Math.max(0, fbPending - (onBlockId ? 1 : 0)) : "…",
    sold: sold.length,
    unsold: pool ? unsoldCount : fallbackSets ? fbUnsold : "…",
    board: participants.length,
  };

  function onTabKey(e) {
    const i = TABS.findIndex((t) => t.id === tab);
    let next = null;
    if (e.key === "ArrowRight") next = TABS[(i + 1) % TABS.length];
    if (e.key === "ArrowLeft") next = TABS[(i - 1 + TABS.length) % TABS.length];
    if (e.key === "Home") next = TABS[0];
    if (e.key === "End") next = TABS[TABS.length - 1];
    if (!next) return;
    e.preventDefault();
    setTab(next.id);
    tabRefs.current[next.id]?.focus();
  }

  const needsPool = tab === "upcoming" || tab === "unsold";

  return (
    <div className="stats">
      <div className="stats__tabs" role="tablist" aria-label="Auction stats" onKeyDown={onTabKey}>
        {TABS.map((t) => (
          <button
            key={t.id}
            ref={(el) => (tabRefs.current[t.id] = el)}
            type="button"
            role="tab"
            id={`stats-tab-${t.id}`}
            aria-selected={tab === t.id}
            aria-controls="stats-panel"
            tabIndex={tab === t.id ? 0 : -1}
            className={`stats__tab ${tab === t.id ? "is-active" : ""}`}
            onClick={() => setTab(t.id)}
          >
            {t.label}
            <span className="stats__count tabular">{counts[t.id]}</span>
          </button>
        ))}
      </div>

      <div className="stats__panel" role="tabpanel" id="stats-panel" aria-labelledby={`stats-tab-${tab}`}>
        {needsPool && error && !pool && fallbackSets && (
          <CountsOnly sets={fallbackSets} tab={tab} currentOrder={roomState.current_set_order} onRetry={() => setAttempt((n) => n + 1)} />
        )}
        {needsPool && error && !pool && !fallbackSets && (
          <div className="stats__empty">
            <p>Couldn't load the player list.</p>
            <button type="button" className="ui-btn ui-btn--outline ui-btn--sm" onClick={() => setAttempt((n) => n + 1)}>
              Try again
            </button>
          </div>
        )}
        {needsPool && !error && !pool && <StatsSkeleton />}
        {tab === "upcoming" && pool && (
          <UpcomingTab sets={sets} currentOrder={roomState.current_set_order} />
        )}
        {tab === "unsold" && pool && <UnsoldTab sets={sets} />}
        {tab === "sold" && <SoldTab rows={sold} />}
        {tab === "board" && <BoardTab rows={board} roomState={roomState} />}
      </div>
    </div>
  );
}

function CountsOnly({ sets, tab, currentOrder, onRetry }) {
  const rows = sets.filter((s) => (tab === "unsold" ? s.unsold > 0 : s.pending > 0));
  return (
    <>
      <div className="stats__warn">
        <span>Player names need the latest backend. Restart the server, then</span>
        <button type="button" className="ui-btn ui-btn--outline ui-btn--sm" onClick={onRetry}>
          Try again
        </button>
      </div>
      {rows.length === 0 && <p className="stats__empty">Nothing here yet.</p>}
      {rows.map((s) => (
        <section key={s.set_order} className={`pset ${s.set_order === currentOrder ? "is-live" : ""}`}>
          <div className="pset__head pset__head--static">
            <span className="pset__no tabular">{String(s.set_order).padStart(2, "0")}</span>
            <span className="pset__title">
              <span className="pset__name">{s.set_name}</span>
              <span className="pset__sub">
                {tab === "unsold" ? `${s.unsold} unsold` : `${s.pending} left · ${s.sold} sold · ${s.unsold} unsold`}
              </span>
            </span>
            {s.set_order === currentOrder && <span className="pset__live">On now</span>}
          </div>
        </section>
      ))}
    </>
  );
}

function StatsSkeleton() {
  return (
    <div className="stats__skeleton" aria-hidden="true">
      {Array.from({ length: 6 }, (_, i) => (
        <span key={i} />
      ))}
    </div>
  );
}

function PlayerCard({ p, tone }) {
  return (
    <li className={`pcard ${tone ? `pcard--${tone}` : ""}`}>
      <span className="pcard__name">{p.name}</span>
      <span className="pcard__meta">
        <RoleBadge role={p.role} />
        {p.is_overseas && <span className="pcard__os">OS</span>}
        <MoneyText lakhs={p.effective_base_price} tone="plain" className="pcard__price" />
      </span>
    </li>
  );
}

function SetGroup({ set, players, live, defaultOpen, tone }) {
  const [open, setOpen] = useState(defaultOpen);
  const pct = (n) => (set.total ? `${(n / set.total) * 100}%` : "0%");
  return (
    <section className={`pset ${live ? "is-live" : ""} ${open ? "is-open" : ""}`}>
      <button type="button" className="pset__head" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        <span className="pset__no tabular">{String(set.order).padStart(2, "0")}</span>
        <span className="pset__title">
          <span className="pset__name">{set.name}</span>
          <span className="pset__sub">
            {players.length} {players.length === 1 ? "player" : "players"}
            {tone !== "unsold" && ` · ${set.sold} sold · ${set.unsold.length} unsold`}
          </span>
        </span>
        {live && <span className="pset__live">On now</span>}
        <ChevronDown size={18} className="pset__chev" aria-hidden="true" />
      </button>
      {tone !== "unsold" && (
        <div className="pset__bar" aria-hidden="true">
          <span className="pset__bar-sold" style={{ width: pct(set.sold) }} />
          <span className="pset__bar-unsold" style={{ width: pct(set.unsold.length) }} />
        </div>
      )}
      {open && (
        <ul className="pset__grid">
          {players.map((p) => (
            <PlayerCard key={p.room_player_id} p={p} tone={tone} />
          ))}
        </ul>
      )}
    </section>
  );
}

function UpcomingTab({ sets, currentOrder }) {
  const groups = sets.filter((s) => s.upcoming.length > 0);
  if (groups.length === 0) return <p className="stats__empty">No players left to auction.</p>;
  return (
    <>
      <p className="stats__note">The next player is picked at random from the set that's on now.</p>
      {groups.map((s) => (
        <SetGroup
          key={s.order}
          set={s}
          players={s.upcoming}
          live={s.order === currentOrder}
          defaultOpen
        />
      ))}
    </>
  );
}

function UnsoldTab({ sets }) {
  const groups = sets.filter((s) => s.unsold.length > 0);
  if (groups.length === 0) return <p className="stats__empty">No unsold players yet.</p>;
  return groups.map((s) => (
    <SetGroup key={s.order} set={s} players={s.unsold} defaultOpen tone="unsold" />
  ));
}

function SoldTab({ rows }) {
  if (rows.length === 0) return <p className="stats__empty">Nobody sold yet. First paddle up wins.</p>;
  return (
    <ol className="sold-list">
      {rows.map((r, i) => (
        <li key={r.room_player_id} className="sold-list__row" style={{ "--team": teamColor(r.team_name) }}>
          <span className="sold-list__rank tabular">{i + 1}</span>
          <div className="sold-list__who">
            <span className="sold-list__name">{r.name}</span>
            <span className="sold-list__meta">
              <RoleBadge role={r.role} />
              {r.is_overseas && <span className="pcard__os">OS</span>}
            </span>
          </div>
          <TeamChip teamName={r.team_name} size="sm" />
          <MoneyText lakhs={r.sold_price} className="sold-list__price" />
        </li>
      ))}
    </ol>
  );
}

function BoardTab({ rows, roomState }) {
  return (
    <ol className="board">
      {rows.map((p, i) => (
        <li key={p.id} className={`board__row ${i === 0 ? "is-top" : ""}`} style={{ "--team": teamColor(p.team_name) }}>
          <span className="board__rank tabular">{i + 1}</span>
          <TeamChip teamName={p.team_name} username={p.username} />
          <div className="board__stat">
            <span className="eyebrow">Squad</span>
            <span className="tabular">
              {p.players_bought_count}/{roomState.max_squad_size}
            </span>
          </div>
          <div className="board__stat">
            <span className="eyebrow">OS</span>
            <span className="tabular">
              {p.overseas_bought_count}/{roomState.max_overseas}
            </span>
          </div>
          <div className="board__stat">
            <span className="eyebrow">Spent</span>
            <MoneyText lakhs={p.spent} tone="plain" />
          </div>
          <div className="board__stat">
            <span className="eyebrow">Purse</span>
            <MoneyText lakhs={p.remaining_purse} />
          </div>
        </li>
      ))}
    </ol>
  );
}
