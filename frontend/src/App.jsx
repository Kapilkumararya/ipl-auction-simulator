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
      <div className="card" style={{ maxWidth: "560px", margin: "2rem auto", textAlign: "center" }}>
        {errorMsg ? (
          <>
            <div className="error-banner" style={{ marginBottom: "1rem" }}>
              {errorMsg}
            </div>
            <button type="button" className="btn btn-secondary" onClick={onLeaveRoom}>
              Return to Lobby
            </button>
          </>
        ) : (
          <p className="muted">Connecting to room {roomCode}...</p>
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
    setActiveRoomCode(upper);
    setActiveView("room");
  }

  function handleLeaveRoom() {
    sessionStorage.removeItem(ROOM_STORAGE_KEY);
    setActiveRoomCode(null);
    setActiveView("lobby");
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
          <div className="card muted" style={{ maxWidth: "420px", margin: "3rem auto", textAlign: "center" }}>
            Loading session...
          </div>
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
        onNavigate={setActiveView}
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
          <LobbyPage onEnterRoom={handleEnterRoom} />
        )}
      </main>
    </div>
  );
}

export default App;
