import { useState } from "react";
import { authApi, setStoredToken } from "../api/client";

export function AuthPage({ onAuthenticated }) {
  const [mode, setMode] = useState("login");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res =
        mode === "register"
          ? await authApi.register({ username, email, password })
          : await authApi.login({ username_or_email: identifier, password });
      setStoredToken(res.access_token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-wrapper">
      <div className="card">
        <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1.2rem" }}>
          <button
            type="button"
            className={`btn ${mode === "login" ? "btn-primary" : "btn-secondary"}`}
            style={{ flex: 1 }}
            onClick={() => {
              setMode("login");
              setError(null);
            }}
          >
            Log In
          </button>
          <button
            type="button"
            className={`btn ${mode === "register" ? "btn-primary" : "btn-secondary"}`}
            style={{ flex: 1 }}
            onClick={() => {
              setMode("register");
              setError(null);
            }}
          >
            Register
          </button>
        </div>

        <h2 className="card-title">
          {mode === "login" ? "Welcome back to the Auction Room" : "Create your Franchise Owner Account"}
        </h2>
        <p className="muted" style={{ marginTop: 0, marginBottom: "1.1rem", fontSize: "0.9rem" }}>
          {mode === "login"
            ? "Sign in to host or join live multiplayer IPL auctions."
            : "Your drafted squads are permanently saved under My Teams."}
        </p>

        {error && (
          <div className="error-banner" style={{ marginBottom: "1rem" }}>
            {error}
          </div>
        )}

        <form className="form-grid" onSubmit={handleSubmit}>
          {mode === "register" ? (
            <>
              <div className="field">
                <label htmlFor="reg-username">Username</label>
                <input
                  id="reg-username"
                  type="text"
                  required
                  minLength={3}
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="e.g. captain_ms"
                />
              </div>
              <div className="field">
                <label htmlFor="reg-email">Email</label>
                <input
                  id="reg-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                />
              </div>
            </>
          ) : (
            <div className="field">
              <label htmlFor="login-id">Username or Email</label>
              <input
                id="login-id"
                type="text"
                required
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                placeholder="username or email"
              />
            </div>
          )}

          <div className="field">
            <label htmlFor="auth-password">Password</label>
            <input
              id="auth-password"
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimum 6 characters"
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting
              ? "Please wait..."
              : mode === "login"
              ? "Sign In"
              : "Create Account"}
          </button>
        </form>
      </div>
    </div>
  );
}
