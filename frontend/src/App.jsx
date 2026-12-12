import { useEffect, useState } from "react";
import { authApi, getStoredToken, setStoredToken } from "./api/client";
import { Navbar } from "./components/Navbar";
import { useAuctionSocket } from "./hooks/useAuctionSocket";
import { AuthPage } from "./pages/AuthPage";
import { LiveAuctionPage } from "./pages/LiveAuctionPage";
import { LobbyPage } from "./pages/LobbyPage";
import { MyTeamsPage } from "./pages/MyTeamsPage";
import { WaitingRoom } from "./pages/WaitingRoom";

const ROOM_STORAGE_KEY = "ipl_auction_active_room";
// Remembered after you leave, so the lobby can offer "Rejoin". New key; the
// existing token/session keys are unchanged.
const LAST_ROOM_KEY = "ipl_auction_last_room";

function RoomContainer({
  roomCode,
  currentUser,
  onLeaveRoom,
  onGoToMyTeams,
}) {
  const {
    roomState,
    connectionStatus,
    bidLog,
    errorMsg,
    clearError,
    bannerMsg,
    startAuction,
    placeBid,
    passPlayer,
    togglePauseResume,
  } = useAuctionSocket(roomCode);

  if (!roomState) {
    return (
      <div className="room-loading">
        {errorMsg ? (
          <>
            <h1 className="page-title">Couldn't open room {roomCode}</h1>
            <p className="field__error" role="alert">
              {errorMsg}
            </p>
            <button type="button" className="ui-btn ui-btn--live ui-btn--lg" onClick={onLeaveRoom}>
              Back to lobby
            </button>
          </>
        ) : (
          <>
            <div className="skeleton room-loading__strip" />
            <div className="skeleton room-loading__stage" />
            <p className="muted" role="status">
              Connecting to room {roomCode}...
            </p>
          </>
        )}
      </div>
    );
  }

  if (roomState.status === "LOBBY") {
    return (
      <WaitingRoom
        roomState={roomState}
        currentUser={currentUser}
        connectionStatus={connectionStatus}
        onStartAuction={startAuction}
        onLeaveRoom={onLeaveRoom}
      />
    );
  }

  return (
    <LiveAuctionPage
      roomState={roomState}
      currentUser={currentUser}
      connectionStatus={connectionStatus}
      bidLog={bidLog}
      errorMsg={errorMsg}
      clearError={clearError}
      bannerMsg={bannerMsg}
      onPlaceBid={placeBid}
      onPassPlayer={passPlayer}
      onTogglePause={togglePauseResume}
      onGoToMyTeams={onGoToMyTeams}
      onLeaveRoom={onLeaveRoom}
    />
  );
}

export function App() {
  const [user, setUser] = useState(null);
  const [bootstrapping, setBootstrapping] = useState(true);
  const [activeRoomCode, setActiveRoomCode] = useState(
    () => sessionStorage.getItem(ROOM_STORAGE_KEY) || null
  );
  const [activeView, setActiveView] = useState(() =>
    sessionStorage.getItem(ROOM_STORAGE_KEY) ? "room" : "lobby"
  );

  useEffect(() => {
    async function restoreSession() {
      const token = getStoredToken();
      if (!token) {
        setBootstrapping(false);
        return;
      }
      try {
        const me = await authApi.me();
        setUser(me);
      } catch {
        setStoredToken(null);
        sessionStorage.removeItem(ROOM_STORAGE_KEY);
        setActiveRoomCode(null);
      } finally {
        setBootstrapping(false);
      }
    }
    restoreSession();
  }, []);

  function handleEnterRoom(code) {
    const upper = code.toUpperCase();
    sessionStorage.setItem(ROOM_STORAGE_KEY, upper);
    localStorage.setItem(LAST_ROOM_KEY, upper);
    setActiveRoomCode(upper);
    setActiveView("room");
  }

  function handleLeaveRoom() {
    sessionStorage.removeItem(ROOM_STORAGE_KEY);
    setActiveRoomCode(null);
    setActiveView("lobby");
  }

  // Match Sim lives inside a finished room: open the room and scroll to it.
  function handleNavigate(view) {
    if (view === "matchsim") {
      setActiveView("room");
      setTimeout(() => document.getElementById("match-sim")?.scrollIntoView({ block: "start" }), 300);
      return;
    }
    setActiveView(view);
  }

  function handleLogout() {
    setStoredToken(null);
    sessionStorage.removeItem(ROOM_STORAGE_KEY);
    setUser(null);
    setActiveRoomCode(null);
    setActiveView("lobby");
  }

  if (bootstrapping) {
    return (
      <div className="app-shell">
        <Navbar user={null} />
        <main className="main-container">
          <p className="muted boot" role="status">
            Loading your session...
          </p>
        </main>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <Navbar
        user={user}
        activeView={activeView}
        activeRoomCode={activeRoomCode}
        onNavigate={handleNavigate}
        onLogout={handleLogout}
      />

      <main className="main-container">
        {!user ? (
          <AuthPage onAuthenticated={setUser} />
        ) : activeView === "room" && activeRoomCode ? (
          <RoomContainer
            roomCode={activeRoomCode}
            currentUser={user}
            onLeaveRoom={handleLeaveRoom}
            onGoToMyTeams={() => setActiveView("teams")}
          />
        ) : activeView === "teams" ? (
          <MyTeamsPage onGoLobby={() => setActiveView("lobby")} />
        ) : (
          <LobbyPage
            currentUser={user}
            lastRoomCode={localStorage.getItem(LAST_ROOM_KEY)}
            onEnterRoom={handleEnterRoom}
          />
        )}
      </main>
    </div>
  );
}

export default App;
