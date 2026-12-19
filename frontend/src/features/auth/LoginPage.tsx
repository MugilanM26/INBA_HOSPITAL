import { useState, type FormEvent } from "react";
import { Eye, EyeOff, LockKeyhole, UserRound } from "lucide-react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "./AuthContext";
import { apiErrorMessage } from "../../services/api";

export default function LoginPage() {
  const { user, login, error: sessionError } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  if (user) {
    return <Navigate replace to="/" />;
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(username.trim(), password);
      const destination =
        (location.state as { from?: string } | null)?.from ?? "/";
      navigate(destination, { replace: true });
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setSubmitting(false);
      setPassword("");
    }
  }

  return (
    <main className="login-page">
      <section aria-labelledby="login-title" className="login-card">
        <div className="login-brand">
          <img alt="" src="/assets/inba-hospital-logo.jpeg" />
          <div>
            <strong>INBA Hospital</strong>
            <span>SECURE STAFF ACCESS</span>
          </div>
        </div>
        <div className="login-heading">
          <span className="eyebrow">WELCOME BACK</span>
          <h1 id="login-title">Sign in to your workspace</h1>
          <p>Use your hospital account to continue.</p>
        </div>
        <form className="login-form" onSubmit={(event) => void submit(event)}>
          <label className="form-field">
            <span>Username</span>
            <span className="form-input-wrap">
              <UserRound aria-hidden="true" size={17} />
              <input
                autoComplete="username"
                maxLength={100}
                onChange={(event) => setUsername(event.target.value)}
                required
                value={username}
              />
            </span>
          </label>
          <label className="form-field">
            <span>Password</span>
            <span className="form-input-wrap">
              <LockKeyhole aria-hidden="true" size={17} />
              <input
                autoComplete="current-password"
                onChange={(event) => setPassword(event.target.value)}
                required
                type={showPassword ? "text" : "password"}
                value={password}
              />
              <button
                aria-label={showPassword ? "Hide password" : "Show password"}
                className="password-toggle"
                onClick={() => setShowPassword((visible) => !visible)}
                type="button"
              >
                {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
              </button>
            </span>
          </label>
          {(error || sessionError) && (
            <div className="form-alert" role="alert">
              {error || sessionError}
            </div>
          )}
          <button
            className="primary-button login-submit"
            disabled={submitting || !username.trim() || !password}
            type="submit"
          >
            {submitting ? "Signing in..." : "Sign in"}
          </button>
        </form>
        <p className="login-security">
          Your password is used only for sign-in and is never saved in this
          browser.
        </p>
      </section>
    </main>
  );
}
