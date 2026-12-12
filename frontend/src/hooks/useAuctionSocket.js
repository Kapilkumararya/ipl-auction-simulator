import { useCallback, useEffect, useRef, useState } from "react";
import { getStoredToken, roomsApi } from "../api/client";
import { formatLakhs } from "../utils/currency";

function buildWsUrl(code, token) {
  const configuredBase = import.meta.env.VITE_WS_BASE_URL;
  if (configuredBase) {
    return `${configuredBase}/ws/rooms/${code}?token=${encodeURIComponent(token)}`;
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/ws/rooms/${code}?token=${encodeURIComponent(token)}`;
}

export function useAuctionSocket(roomCode) {
  const [roomState, setRoomState] = useState(null);
  const [connectionStatus, setConnectionStatus] = useState("disconnected");
  const [bidLog, setBidLog] = useState([]);
  const [errorMsg, setErrorMsg] = useState(null);
  const [bannerMsg, setBannerMsg] = useState(null);

  const wsRef = useRef(null);
  const reconnectTimerRef = useRef(null);
  const attemptRef = useRef(0);
  const closedByUserRef = useRef(false);

  const appendLog = useCallback((text, tone = "info") => {
    setBidLog((prev) => [
      { id: `${Date.now()}-${Math.random()}`, text, tone, at: new Date().toLocaleTimeString() },
      ...prev.slice(0, 49),
    ]);
  }, []);

  const handleServerEvent = useCallback(
    (msg) => {
      switch (msg.type) {
        case "ROOM_SNAPSHOT": {
          setRoomState(msg.data);
          break;
        }
        case "SET_STARTED": {
          setRoomState((prev) =>
            prev
              ? {
                  ...prev,
                  status: "IN_PROGRESS",
                  current_set_order: msg.set_order,
                  current_set_name: msg.set_name,
                  timer_duration: msg.timer_duration,
                }
              : prev
          );
          appendLog(`Set started: ${msg.set_name} (${msg.players_count} players)`, "set");
          break;
        }
        case "NEW_PLAYER": {
          setRoomState((prev) =>
            prev
              ? {
                  ...prev,
                  status: "IN_PROGRESS",
                  current_player: msg.player,
                  current_bid: null,
                  required_next_bid: msg.required_next_bid,
                  highest_bidder_participant_id: null,
                  highest_bidder_team_name: null,
                  timer_remaining: msg.timer_remaining,
                  timer_duration: msg.timer_duration,
                  passed_participant_ids: [],
                  bid_history: [],
                  remaining_players_in_set: msg.remaining_players_in_set,
                  participants: prev.participants.map((p) => ({ ...p, is_passed: false })),
                }
              : prev
          );
          setBannerMsg(null);
          appendLog(
            `On the block: ${msg.player.name} (${msg.player.role}) — Base ${formatLakhs(
              msg.player.effective_base_price
            )}`,
            "player"
          );
          break;
        }
        case "BID_ACCEPTED": {
          setRoomState((prev) =>
            prev
              ? {
                  ...prev,
                  current_bid: msg.bid_amount,
                  required_next_bid: msg.required_next_bid,
                  highest_bidder_participant_id: msg.participant_id,
                  highest_bidder_team_name: msg.team_name,
                  timer_remaining: msg.timer_remaining,
                  timer_duration: msg.timer_duration,
                  bid_history: [
                    ...prev.bid_history,
                    {
                      participant_id: msg.participant_id,
                      team_name: msg.team_name,
                      amount: msg.bid_amount,
                    },
                  ],
                }
              : prev
          );
          setErrorMsg(null);
          appendLog(`${msg.team_name} bid ${formatLakhs(msg.bid_amount)}`, "bid");
          break;
        }
        case "TIMER_TICK": {
          setRoomState((prev) =>
            prev
              ? {
                  ...prev,
                  timer_remaining: msg.timer_remaining,
                  timer_duration: msg.timer_duration ?? prev.timer_duration,
                }
              : prev
          );
          break;
        }
        case "PLAYER_PASSED": {
          setRoomState((prev) =>
            prev
              ? {
                  ...prev,
                  passed_participant_ids: msg.passed_participant_ids,
                  participants: prev.participants.map((p) =>
                    p.id === msg.participant_id ? { ...p, is_passed: true } : p
                  ),
                }
              : prev
          );
          appendLog(`${msg.team_name} passed`, "pass");
          break;
        }
        case "PLAYER_SOLD": {
          setRoomState((prev) => {
            if (!prev) return prev;
            const soldEntry = {
              room_player_id: msg.room_player_id,
              player_id: msg.player_id,
              name: msg.player_name,
              role: msg.role,
              country: msg.country,
              is_overseas: msg.is_overseas,
              sold_price: msg.sold_price,
            };
            return {
              ...prev,
              current_player: null,
              current_bid: null,
              required_next_bid: null,
              highest_bidder_participant_id: null,
              highest_bidder_team_name: null,
              passed_participant_ids: [],
              participants: prev.participants.map((p) =>
                p.id === msg.sold_to_participant_id
                  ? {
                      ...p,
                      remaining_purse: msg.buyer_remaining_purse,
                      players_bought_count: msg.buyer_players_bought_count,
                      overseas_bought_count: msg.buyer_overseas_bought_count,
                      max_allowed_bid: msg.buyer_max_allowed_bid,
                      is_passed: false,
                      bought_players: [...p.bought_players, soldEntry],
                    }
                  : { ...p, is_passed: false }
              ),
            };
          });
          appendLog(
            `SOLD! ${msg.player_name} → ${msg.team_name} for ${formatLakhs(msg.sold_price)}`,
            "sold"
          );
          break;
        }
        case "PLAYER_UNSOLD": {
          setRoomState((prev) =>
            prev
              ? {
                  ...prev,
                  current_player: null,
                  current_bid: null,
                  required_next_bid: null,
                  highest_bidder_participant_id: null,
                  highest_bidder_team_name: null,
                  passed_participant_ids: [],
                }
              : prev
          );
          appendLog(`UNSOLD: ${msg.player_name}`, "unsold");
          break;
        }
        case "AUCTION_PAUSED": {
          setRoomState((prev) =>
            prev
              ? { ...prev, status: "PAUSED", timer_remaining: msg.timer_remaining ?? prev.timer_remaining }
              : prev
          );
          setBannerMsg(msg.reason || "Auction paused");
          appendLog(msg.reason || "Auction paused", "warn");
          break;
        }
        case "AUCTION_RESUMED": {
          setRoomState((prev) =>
            prev
              ? {
                  ...prev,
                  status: "IN_PROGRESS",
                  timer_remaining: msg.timer_remaining ?? prev.timer_remaining,
                }
              : prev
          );
          setBannerMsg(null);
          appendLog("Auction resumed", "info");
          break;
        }
        case "HOST_TRANSFERRED": {
          setRoomState((prev) => (prev ? { ...prev, host_user_id: msg.host_user_id } : prev));
          setBannerMsg(`Host transferred to ${msg.team_name} (${msg.reason})`);
          appendLog(`Host transferred to ${msg.team_name}`, "warn");
          break;
        }
        case "PARTICIPANT_STATUS": {
          setRoomState((prev) =>
            prev
              ? {
                  ...prev,
                  participants: prev.participants.map((p) =>
                    p.user_id === msg.user_id ? { ...p, is_connected: msg.is_connected } : p
                  ),
                }
              : prev
          );
          break;
        }
        case "AUCTION_COMPLETED": {
          setRoomState((prev) =>
            prev
              ? {
                  ...prev,
                  status: "COMPLETED",
                  current_player: null,
                  timer_remaining: 0,
                }
              : prev
          );
          appendLog("Auction completed! All squads saved to My Teams.", "sold");
          break;
        }
        case "ERROR": {
          setErrorMsg(msg.detail || "Action rejected");
          break;
        }
        default:
          break;
      }
    },
    [appendLog]
  );

  useEffect(() => {
    if (!roomCode) {
      setRoomState(null);
      setConnectionStatus("disconnected");
      return undefined;
    }

    closedByUserRef.current = false;
    attemptRef.current = 0;

    async function fetchSnapshotFallback() {
      try {
        const snapshot = await roomsApi.getState(roomCode);
        setRoomState(snapshot);
      } catch (err) {
        setErrorMsg(err.message);
      }
    }

    let connectTimer = null;

    function connect() {
      const token = getStoredToken();
      if (!token || closedByUserRef.current) return;

      setConnectionStatus(attemptRef.current > 0 ? "reconnecting" : "connecting");
      const ws = new WebSocket(buildWsUrl(roomCode, token));
      wsRef.current = ws;

      ws.onopen = () => {
        if (closedByUserRef.current || ws._abortedByClient) {
          ws.close(1000, "Client closed");
          return;
        }
        const wasReconnect = attemptRef.current > 0;
        attemptRef.current = 0;
        setConnectionStatus("connected");
        setErrorMsg(null);
        if (wasReconnect) {
          fetchSnapshotFallback();
        }
      };

      ws.onmessage = (event) => {
        if (ws._abortedByClient) return;
        try {
          const parsed = JSON.parse(event.data);
          handleServerEvent(parsed);
        } catch {
          // Ignore malformed frame
        }
      };

      ws.onerror = () => {
        // onclose handles reconnect cleanly
      };

      ws.onclose = () => {
        if (wsRef.current === ws) {
          wsRef.current = null;
        }
        if (closedByUserRef.current || ws._abortedByClient) {
          if (closedByUserRef.current) {
            setConnectionStatus("disconnected");
          }
          return;
        }
        attemptRef.current += 1;
        setConnectionStatus("reconnecting");
        const delayMs = Math.min(4000, 700 * Math.pow(1.5, attemptRef.current - 1));
        reconnectTimerRef.current = setTimeout(connect, delayMs);
      };
    }

    fetchSnapshotFallback();
    // Small delay avoids React 18 StrictMode double-mount aborting a WebSocket mid-handshake
    connectTimer = setTimeout(connect, 50);

    return () => {
      closedByUserRef.current = true;
      if (connectTimer) {
        clearTimeout(connectTimer);
      }
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
      }
      if (wsRef.current) {
        const ws = wsRef.current;
        ws._abortedByClient = true;
        if (ws.readyState === WebSocket.OPEN) {
          ws.close(1000, "Component unmounted");
        }
        wsRef.current = null;
      }
    };
  }, [roomCode, handleServerEvent]);

  const sendEvent = useCallback((payload) => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      setErrorMsg("WebSocket is not connected yet");
      return;
    }
    ws.send(JSON.stringify(payload));
  }, []);

  const startAuction = useCallback(() => sendEvent({ type: "START_AUCTION" }), [sendEvent]);
  const placeBid = useCallback(
    (expectedAmount) => sendEvent({ type: "PLACE_BID", expected_amount: expectedAmount }),
    [sendEvent]
  );
  const passPlayer = useCallback(() => sendEvent({ type: "PASS_PLAYER" }), [sendEvent]);
  const togglePauseResume = useCallback(() => sendEvent({ type: "PAUSE_RESUME" }), [sendEvent]);

  return {
    roomState,
    connectionStatus,
    bidLog,
    errorMsg,
    clearError: () => setErrorMsg(null),
    bannerMsg,
    startAuction,
    placeBid,
    passPlayer,
    togglePauseResume,
  };
}
