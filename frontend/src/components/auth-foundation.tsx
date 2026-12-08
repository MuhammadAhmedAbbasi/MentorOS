"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  ArrowUpRight,
  Check,
  Eye,
  EyeOff,
  LoaderCircle,
  ShieldCheck,
} from "lucide-react";
import { Brand } from "./brand";
import { ApiError } from "@/services/api";
import { useAuth } from "./auth-provider";
import { useRouter } from "next/navigation";
import { validateCredentials } from "@/lib/validation";

export function AuthFoundation() {
  const params = useSearchParams();
  const register = params.get("mode") === "register";
  const { client, setUser, logout: signOut } = useAuth();
  const router = useRouter();
  const completed = useRef(false);
  const active = useRef(true);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [pending, setPending] = useState(false);
  const [errors, setErrors] = useState<Partial<Record<string, string>>>({});
  const [error, setError] = useState("");
  const [requestId, setRequestId] = useState<string | undefined>();
  const [connected, setConnected] = useState("");
  const inFlight = useRef(false);
  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
      if (!completed.current && inFlight.current) client.setToken(null);
    };
  }, [client]);
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (inFlight.current) return;
    const fields = validateCredentials(email, password);
    setErrors(fields);
    if (Object.keys(fields).length) return;
    inFlight.current = true;
    setPending(true);
    setError("");
    setRequestId(undefined);
    client.setToken(null);
    setUser(null);
    try {
      const result = await (register
        ? client.register({ email, password })
        : client.login({ email, password }));
      const current = await client.me();
      if (!active.current || !client.isAuthenticated) return;
      if (current.id !== result.user.id)
        throw new ApiError(502, "invalid_response");
      setConnected(current.email ?? result.user.email);
      completed.current = true;
      setUser(current);
      router.push("/learn");
      setPassword("");
    } catch (failure) {
      if (!active.current) return;
      client.setToken(null);
      const e = failure instanceof ApiError ? failure : null;
      setError(
        e?.message ??
          "We couldn’t connect. Your input is still here; try again when the service is available.",
      );
      setRequestId(e?.requestId ?? undefined);
    } finally {
      inFlight.current = false;
      if (active.current) setPending(false);
    }
  }
  async function logout() {
    setPending(true);
    try {
      await signOut();
    } catch {
      setError(
        "Signed out on this browser. The service could not confirm revocation; the server session will expire.",
      );
    } finally {
      setConnected("");
      setPending(false);
    }
  }
  return (
    <div className="auth-page">
      <header>
        <Brand />
        <Link href="/">
          <ArrowLeft size={15} /> Back to home
        </Link>
      </header>
      <main id="main" className="auth-layout">
        <div className="auth-story">
          <span className="eyebrow light-muted">
            A SPACE FOR YOUR WAY OF THINKING
          </span>
          <h1>
            Good questions
            <br />
            deserve <em>room.</em>
          </h1>
          <p>
            Bring your curiosity.
            <br />
            We’ll start with one idea at a time.
          </p>
          <div className="auth-fraction" aria-hidden="true">
            <span>½</span>
            <i />
            <span>²⁄₄</span>
          </div>
          <div className="auth-story-note">
            <ShieldCheck size={17} />
            <span>
              Current teaching: authored fractions.
              <br />
              Clear sources. Verified exercises.
            </span>
          </div>
        </div>
        <section className="auth-card">
          {connected ? (
            <>
              <span className="auth-success-icon">
                <Check size={24} />
              </span>
              <span className="eyebrow light-muted">
                JAVA CONNECTION VERIFIED
              </span>
              <h2>You’re connected.</h2>
              <p>
                Signed in as <strong>{connected}</strong>.
              </p>
              <div className="auth-preview-note">
                Your learning space is ready. Your token stays in memory;
                refreshing the page requires signing in again.
              </div>
              <Link href="/learn" className="button button-blue">
                Open your learning space <ArrowUpRight size={16} />
              </Link>
              <button
                className="auth-logout"
                onClick={logout}
                disabled={pending}
              >
                Sign out of this session
              </button>
            </>
          ) : (
            <>
              <span className="eyebrow light-muted">
                {register ? "YOUR STARTING POINT" : "WELCOME BACK"}
              </span>
              <h2>
                {register ? "Make a little space." : "Back to your learning."}
              </h2>
              <p>
                {register
                  ? "Create your account. Let curiosity lead."
                  : "Sign in with your MentorOS account."}
              </p>
              <div className="auth-preview-note">
                Day 15 design checkpoint · real Java authentication. Onboarding
                and the live workspace follow visual approval.
              </div>
              <form onSubmit={submit} noValidate>
                <div className="form-field">
                  <label htmlFor="email">Email address</label>
                  <input
                    id="email"
                    type="email"
                    autoComplete="email"
                    maxLength={254}
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    aria-invalid={!!errors.email}
                    aria-describedby={errors.email ? "email-error" : undefined}
                    placeholder="you@example.com"
                    required
                  />
                  {errors.email && (
                    <span id="email-error" className="field-error">
                      {errors.email}
                    </span>
                  )}
                </div>
                <div className="form-field">
                  <label htmlFor="password">Password</label>
                  <div className="password-input">
                    <input
                      id="password"
                      type={showPassword ? "text" : "password"}
                      autoComplete={
                        register ? "new-password" : "current-password"
                      }
                      value={password}
                      onChange={(event) => setPassword(event.target.value)}
                      aria-invalid={!!errors.password}
                      aria-describedby="password-help"
                      required
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      aria-label={
                        showPassword ? "Hide password" : "Show password"
                      }
                    >
                      {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                    </button>
                  </div>
                  <small id="password-help">
                    {errors.password ??
                      "12–72 UTF-8 bytes. Spaces are preserved."}
                  </small>
                </div>
                {error && (
                  <div className="form-error" role="alert">
                    {error}
                    {requestId && <small>Support reference: {requestId}</small>}
                  </div>
                )}
                <button
                  className="button button-blue auth-submit"
                  disabled={pending}
                  type="submit"
                >
                  {pending ? (
                    <>
                      <LoaderCircle className="spin" size={17} /> Connecting to
                      your account…
                    </>
                  ) : (
                    <>
                      {register ? "Create account" : "Sign in"}
                      <ArrowUpRight size={16} />
                    </>
                  )}
                </button>
              </form>
              <div className="auth-switch">
                {register ? "Already have an account?" : "New to MentorOS?"}{" "}
                <Link href={register ? "/sign-in" : "/sign-in?mode=register"}>
                  {register ? "Sign in" : "Create an account"}
                </Link>
              </div>
            </>
          )}
          <p className="auth-session-note">
            <ShieldCheck size={13} /> Memory-only session · refresh requires
            sign-in.
          </p>
        </section>
      </main>
      <footer>
        <span>Understanding starts with a question.</span>
        <Link href="/preview">
          Just exploring? View the design preview <ArrowUpRight size={13} />
        </Link>
      </footer>
    </div>
  );
}
