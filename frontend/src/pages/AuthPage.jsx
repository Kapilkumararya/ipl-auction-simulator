import { useState } from "react";
import { Eye, EyeOff, LogIn, UserPlus } from "lucide-react";
import { authApi, setStoredToken } from "../api/client";
import { Button } from "../components/ui";
import { TEAMS } from "../utils/teams";

export function AuthPage({ onAuthenticated }) {
  const [mode, setMode] = useState("login");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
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

  function switchMode(next) {
    setMode(next);
    setError(null);
  }

  return (
    <div className="auth">
      <section className="auth__poster" aria-hidden="true">
        <div className="auth__wall">
          {TEAMS.map((t) => (
            <span key={t.code} style={{ "--team": t.color }}>
              {t.code}
            </span>
          ))}
        </div>
        <div className="auth__headline">
          <span>Ten franchises.</span>
          <span>One purse each.</span>
          <span className="auth__gold">Every bid live.</span>
        </div>
      </section>

      <section className="auth__panel">
        <div className="tabs" role="tablist" aria-label="Account">
          <button
            type="button"
            role="tab"
            aria-selected={mode === "login"}
            className="tabs__tab"
            onClick={() => switchMode("login")}
          >
            Log in
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "register"}
            className="tabs__tab"
            onClick={() => switchMode("register")}
          >
            Register
          </button>
        </div>

        <h1 className="page-title">{mode === "login" ? "Welcome back" : "Create your account"}</h1>
        <p className="muted auth__sub">
          {mode === "login"
            ? "Sign in to host a room or join one with a code."
            : "Your squads are saved to My Teams after every auction."}
        </p>

        <form className="form" onSubmit={handleSubmit} noValidate={false}>
          {mode === "register" ? (
            <>
              <div className="field">
                <label htmlFor="reg-username">Username</label>
                <input
                  id="reg-username"
                  type="text"
                  autoComplete="username"
                  required
                  minLength={3}
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                />
                <span className="field__help">At least 3 characters. Other players see this.</span>
              </div>
              <div className="field">
                <label htmlFor="reg-email">Email</label>
                <input
                  id="reg-email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
            </>
          ) : (
            <div className="field">
              <label htmlFor="login-id">Username or email</label>
              <input
                id="login-id"
                type="text"
                autoComplete="username"
                required
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
              />
            </div>
          )}

          <div className="field">
            <label htmlFor="auth-password">Password</label>
            <div className="field__affix">
              <input
                id="auth-password"
                type={showPassword ? "text" : "password"}
                autoComplete={mode === "login" ? "current-password" : "new-password"}
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                aria-describedby={error ? "auth-error" : undefined}
              />
              <button
                type="button"
                className="field__toggle"
                onClick={() => setShowPassword((v) => !v)}
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff size={18} aria-hidden="true" /> : <Eye size={18} aria-hidden="true" />}
              </button>
            </div>
            {mode === "register" && <span className="field__help">At least 6 characters.</span>}
          </div>

          {error && (
            <p className="field__error" id="auth-error" role="alert">
              {error}
            </p>
          )}

          <Button
            type="submit"
            variant="live"
            size="lg"
            block
            loading={submitting}
            icon={mode === "login" ? LogIn : UserPlus}
          >
            {mode === "login" ? "Sign in" : "Create account"}
          </Button>
        </form>
      </section>
    </div>
  );
}
