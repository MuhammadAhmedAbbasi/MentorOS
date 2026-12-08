"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  BookOpen,
  ChartNoAxesCombined,
  ChevronRight,
  Compass,
  History,
  LoaderCircle,
  LogOut,
  Menu,
  Plus,
  RefreshCw,
  Settings,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Brand } from "@/components/brand";
import { SafeMarkdown } from "@/components/safe-markdown";
import { usePanelFocus } from "@/lib/use-panel-focus";
import {
  assessmentExplanation,
  nextStepExplanation,
} from "@/lib/learning-copy";
import { ApiError, type Schema } from "@/services/api";
import { ProfileForm } from "./profile-form";
import { DashboardView } from "./dashboard-view";
import { ProgressView } from "./progress-view";
import "./panels.css";
import "./student.css";

type Tab =
  | "overview"
  | "teacher"
  | "subjects"
  | "assessments"
  | "progress"
  | "history"
  | "settings";
type Session = Schema["SessionView"];
type Turn = Schema["TurnResult"];
type Mutation =
  | { kind: "message"; sessionId: string; body: Schema["SendMessage"] }
  | { kind: "answer"; exerciseId: string; body: Schema["Answer"] }
  | { kind: "assign"; sessionId: string; body: Schema["Assign"] }
  | { kind: "close"; sessionId: string; body: Schema["Close"] }
  | { kind: "create"; body: Schema["CreateSession"] };
const navigation = [
  { id: "overview", label: "Overview", icon: Compass },
  { id: "teacher", label: "AI Teacher", icon: Sparkles },
  { id: "subjects", label: "Subjects", icon: BookOpen },
  { id: "assessments", label: "Assessments", icon: ShieldCheck },
  { id: "progress", label: "My progress", icon: ChartNoAxesCombined },
  { id: "history", label: "Learning history", icon: History },
  { id: "settings", label: "Settings", icon: Settings },
] as const;
const mergeMessages = (
  old: Schema["MessageView"][],
  next: Schema["MessageView"][],
) =>
  Array.from(new Map([...old, ...next].map((m) => [m.id, m])).values()).sort(
    (a, b) => a.sequence - b.sequence,
  );
const failureText = (error: unknown) =>
  error instanceof ApiError
    ? `${error.message}${error.retryAfter ? ` Try again after ${error.retryAfter} seconds.` : ""}${error.requestId ? ` Support reference: ${error.requestId}` : ""}`
    : "This request could not be completed. Please try again.";

export function StudentApplication() {
  const auth = useAuth();
  if (!auth.user || !auth.client.isAuthenticated)
    return (
      <main id="main" className="live-gate">
        <Brand />
        <span className="eyebrow">YOUR PERSONAL LEARNING SPACE</span>
        <h1>
          {auth.expired
            ? "Your session has ended."
            : "A little space for your curiosity."}
        </h1>
        <p>
          Sign in to open your own learning history. For your privacy,
          refreshing this page requires signing in again.
        </p>
        <Link href="/sign-in" className="button button-blue">
          Sign in <ArrowRight size={17} />
        </Link>
        <Link href="/">Back to MentorOS</Link>
      </main>
    );
  return <LearningApplication key={auth.user.id} />;
}

function LearningApplication() {
  const { client, user, logout } = useAuth();
  const [tab, setTab] = useState<Tab>("overview");
  const [dashboard, setDashboard] = useState<Schema["DashboardView"] | null>(
    null,
  );
  const [topics, setTopics] = useState<Schema["TopicView"][]>([]);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [sessionCursor, setSessionCursor] = useState<number | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [messages, setMessages] = useState<Schema["MessageView"][]>([]);
  const [messageCursor, setMessageCursor] = useState<number | null>(null);
  const [exercises, setExercises] = useState<Schema["AssessmentView"][]>([]);
  const [draft, setDraft] = useState("");
  const [answer, setAnswer] = useState("");
  const [action, setAction] =
    useState<NonNullable<Schema["SendMessage"]["requestedAction"]>>("explain");
  const [turn, setTurn] = useState<Turn | null>(null);
  const [loading, setLoading] = useState(true);
  const [pending, setPending] = useState(false);
  const busy = useRef(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [recovery, setRecovery] = useState<{
    mutation: Mutation;
    conflict: boolean;
    replay: boolean;
  } | null>(null);
  const [sidebar, setSidebar] = useState(false);
  const [practiceOpen, setPracticeOpen] = useState(true);
  const sidebarRef = useRef<HTMLElement>(null);
  const closeSidebar = useCallback(() => setSidebar(false), []);
  usePanelFocus(sidebarRef, sidebar, "(max-width: 740px)", closeSidebar);
  const selection = useRef(0);
  const mounted = useRef(true);
  useEffect(
    () => () => {
      mounted.current = false;
      selection.current++;
    },
    [],
  );
  const refreshDashboard = useCallback(async () => {
    const result = await client.dashboard();
    if (mounted.current) setDashboard(result);
    return result;
  }, [client]);
  const loadHome = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [home, page] = await Promise.all([
        client.dashboard(),
        client.sessions(),
      ]);
      const lists = await Promise.all(
        home.subjects.map((s) => client.topics(s.id)),
      );
      if (!mounted.current) return;
      setDashboard(home);
      setSessions(page.items);
      setSessionCursor(page.nextCursor);
      setTopics(lists.flat());
    } catch (e) {
      if (mounted.current) setError(failureText(e));
    } finally {
      if (mounted.current) setLoading(false);
    }
  }, [client]);
  useEffect(() => {
    mounted.current = true;
    let cancelled = false;
    queueMicrotask(() => {
      if (!cancelled) void loadHome();
    });
    return () => {
      cancelled = true;
    };
  }, [loadHome]);
  const navigate = (next: Tab) => {
    if (busy.current || recovery) return;
    setTab(next);
    setSidebar(false);
    setError("");
    setNotice("");
  };
  async function openSession(id: string) {
    if (busy.current || recovery) return;
    const request = ++selection.current;
    setLoading(true);
    setError("");
    setTab("teacher");
    setSidebar(false);
    try {
      const [current, page] = await Promise.all([
        client.session(id),
        client.messages(id),
      ]);
      const catalog = await client.assessments(current.topicId);
      if (request !== selection.current || !mounted.current) return;
      setSession(current);
      setMessages(page.items);
      setMessageCursor(page.nextCursor);
      setExercises(catalog);
      setTurn(null);
      if (session?.id !== id) {
        setDraft("");
        setAnswer("");
      }
    } catch (e) {
      if (request === selection.current) setError(failureText(e));
    } finally {
      if (request === selection.current) setLoading(false);
    }
  }
  async function syncSession(id: string) {
    const current = await client.session(id);
    if (!mounted.current) return current;
    setSession(current);
    setSessions((old) => old.map((s) => (s.id === id ? current : s)));
    return current;
  }
  async function runMutation(mutation: Mutation) {
    if (busy.current) return;
    busy.current = true;
    setPending(true);
    setError("");
    setNotice("");
    let committed = false;
    try {
      if (mutation.kind === "message" || mutation.kind === "answer") {
        const result =
          mutation.kind === "message"
            ? await client.sendMessage(mutation.sessionId, mutation.body)
            : await client.answer(mutation.exerciseId, mutation.body);
        if (!mounted.current) return;
        if (
          result.persistence !== "committed" ||
          (result.assessment !== null &&
            !["correct", "incorrect", "ambiguous"].includes(
              result.assessment.result,
            )) ||
          result.sessionId !==
            (mutation.kind === "message"
              ? mutation.sessionId
              : mutation.body.sessionId) ||
          result.submissionId !== mutation.body.submissionId
        )
          throw new ApiError(502, "invalid_response", null, null, true);
        committed = true;
        setMessages((old) => mergeMessages(old, result.messages));
        setTurn(result);
        setSession((old) =>
          old
            ? {
                ...old,
                version: result.version,
                activeAssignment:
                  mutation.kind === "answer" ? null : old.activeAssignment,
              }
            : old,
        );
        if (mutation.kind === "message") setDraft("");
        else setAnswer("");
        setRecovery(null);
        setNotice(
          mutation.kind === "answer"
            ? "Your answer and verified feedback were saved."
            : "Your conversation was saved.",
        );
        await syncSession(result.sessionId);
      } else if (mutation.kind === "assign") {
        const current = await client.assign(mutation.sessionId, mutation.body);
        if (!mounted.current) return;
        committed = true;
        setSession(current);
        setRecovery(null);
        setTurn(null);
        setAnswer("");
        setNotice(
          "An authored exercise is now assigned. Submit your answer in the exercise panel.",
        );
      } else if (mutation.kind === "close") {
        const current = await client.close(mutation.sessionId, mutation.body);
        if (!mounted.current) return;
        committed = true;
        setSession(current);
        setRecovery(null);
        setNotice("This session is closed. Its history remains available.");
      } else {
        const current = await client.createSession(mutation.body);
        if (!mounted.current) return;
        committed = true;
        setSession(current);
        setMessages([]);
        setMessageCursor(null);
        setTurn(null);
        setDraft("");
        setAnswer("");
        const catalog = await client.assessments(current.topicId);
        if (!mounted.current) return;
        setExercises(catalog);
        setSessions((old) => [...old, current]);
        setTab("teacher");
        setRecovery(null);
        setNotice(
          "Your learning session is ready. Start with a question or choose an authored exercise.",
        );
      }
      if (mounted.current) await refreshDashboard();
    } catch (e) {
      if (!mounted.current) return;
      if (committed) {
        setRecovery(null);
        setError(
          "Your change was saved, but the latest view could not be loaded. Refresh saved records before continuing.",
        );
        setRecovery({ mutation, conflict: true, replay: false });
      } else {
        setError(failureText(e));
        const api = e instanceof ApiError ? e : null;
        setRecovery({
          mutation,
          conflict: [400, 403, 404, 409, 413, 422].includes(api?.status ?? 0),
          replay:
            (mutation.kind === "message" || mutation.kind === "answer") &&
            ![400, 401, 403, 404, 409, 413, 422].includes(api?.status ?? 0),
        });
      }
    } finally {
      busy.current = false;
      setPending(false);
    }
  }
  async function reconcile() {
    if (!recovery || busy.current) return;
    busy.current = true;
    setPending(true);
    setError("");
    try {
      if (session) {
        const current = await syncSession(session.id);
        const page = await client.messages(current.id);
        setMessages(page.items);
        setMessageCursor(page.nextCursor);
      }
      const [home, page] = await Promise.all([
        client.dashboard(),
        client.sessions(),
      ]);
      setDashboard(home);
      setSessions(page.items);
      setSessionCursor(page.nextCursor);
      setRecovery(null);
      setNotice(
        "Saved records reloaded. Your unsent input is retained. Review the current state before submitting again.",
      );
    } catch (e) {
      setError(failureText(e));
    } finally {
      busy.current = false;
      setPending(false);
    }
  }
  async function moreSessions() {
    if (busy.current || sessionCursor === null) return;
    busy.current = true;
    setPending(true);
    try {
      const page = await client.sessions(sessionCursor);
      setSessions((old) =>
        Array.from(
          new Map([...old, ...page.items].map((s) => [s.id, s])).values(),
        ),
      );
      setSessionCursor(page.nextCursor);
    } catch (e) {
      setError(failureText(e));
    } finally {
      busy.current = false;
      setPending(false);
    }
  }
  async function moreMessages() {
    if (busy.current || !session || messageCursor === null) return;
    busy.current = true;
    setPending(true);
    try {
      const page = await client.messages(session.id, messageCursor);
      setMessages((old) => mergeMessages(old, page.items));
      setMessageCursor(page.nextCursor);
    } catch (e) {
      setError(failureText(e));
    } finally {
      busy.current = false;
      setPending(false);
    }
  }
  async function saveProfile(patch: Schema["ProfilePatch"]) {
    const profile = await client.updateProfile(patch);
    setDashboard((old) => (old ? { ...old, profile } : old));
    setNotice("Your learning preferences were saved.");
  }
  const locked = pending || loading || !!recovery;
  const chosenTopic = topics.find((t) => t.id === session?.topicId);
  const startTopic = (topic: Schema["TopicView"]) =>
    void runMutation({
      kind: "create",
      body: { topicId: topic.id, title: topic.name },
    });
  const topicPicker = (
    <div className="live-topic-grid">
      {topics.map((topic) => (
        <article className="live-topic" key={topic.id}>
          <span className="eyebrow">
            {topic.teachingSupported
              ? "AUTHORED TEACHING + ASSESSMENT"
              : "ASSESSMENT AVAILABLE"}
          </span>
          <BookOpen size={28} strokeWidth={1.3} />
          <h2>{topic.name}</h2>
          <p>
            {topic.teachingSupported
              ? "Explore clear authored explanations, then practise with a verified exercise."
              : "Practise authored mathematics exercises. Teaching explanations are not available for this topic yet."}
          </p>
          <button
            className="button button-blue"
            disabled={locked}
            onClick={() => startTopic(topic)}
          >
            Start {topic.name.toLowerCase()} <ArrowRight size={16} />
          </button>
        </article>
      ))}
    </div>
  );
  if (loading && !dashboard)
    return (
      <main id="main" className="live-gate">
        <Brand />
        <LoaderCircle className="spin" />
        <p role="status">Opening your learning space…</p>
        {error && <p role="alert">{error}</p>}
      </main>
    );
  if (!dashboard)
    return (
      <main id="main" className="live-gate">
        <h1>Your learning space is temporarily unavailable.</h1>
        <p role="alert">{error}</p>
        <button className="button button-blue" onClick={() => void loadHome()}>
          Try loading again
        </button>
        <button onClick={() => void logout().catch(() => {})}>Sign out</button>
      </main>
    );
  if (!dashboard.profile.onboardingComplete)
    return (
      <main id="main" className="live-onboarding">
        <Brand />
        <ProfileForm profile={dashboard.profile} onSave={saveProfile} initial />
        <button
          className="live-text-button"
          onClick={() => void logout().catch(() => {})}
        >
          Sign out
        </button>
      </main>
    );
  return (
    <div className="workspace live-app">
      <div className="live-topbar">
        <span>
          <ShieldCheck size={13} /> Authored teaching · verified practice
        </span>
        <span>Private learning space · memory-only session</span>
        <Link href="/">
          MentorOS <ArrowRight size={13} />
        </Link>
      </div>
      <div className="workspace-body">
        {sidebar && (
          <button
            className="panel-overlay"
            aria-label="Close navigation"
            onClick={() => setSidebar(false)}
          />
        )}
        <aside
          ref={sidebarRef}
          aria-label="Student navigation"
          className={`workspace-sidebar ${sidebar ? "is-open" : ""}`}
        >
          <div className="workspace-brand">
            <Brand />
            <button
              className="icon-button mobile-only"
              aria-label="Close navigation panel"
              onClick={() => setSidebar(false)}
            >
              <X size={20} />
            </button>
          </div>
          <button
            className="new-session-button"
            disabled={locked}
            onClick={() => navigate("subjects")}
          >
            <Plus size={17} /> New learning session
          </button>
          <span className="sidebar-label">YOUR WORKSPACE</span>
          <nav aria-label="Student workspace">
            {navigation.map((item) => (
              <button
                key={item.id}
                aria-current={tab === item.id ? "page" : undefined}
                disabled={locked}
                className={tab === item.id ? "active" : ""}
                onClick={() => navigate(item.id)}
              >
                <item.icon size={18} />
                {item.label}
              </button>
            ))}
          </nav>
          <div className="live-sidebar-session">
            <span className="sidebar-label">CURRENT SESSION</span>
            {session ? (
              <button disabled={locked} onClick={() => navigate("teacher")}>
                <BookOpen size={15} />
                {session.title}
                <small>{session.status}</small>
              </button>
            ) : (
              <p>Your next question starts here.</p>
            )}
          </div>
          <div className="sidebar-bottom">
            <p className="live-email">{user?.email}</p>
            <button
              className="live-logout"
              disabled={pending}
              onClick={() => void logout().catch(() => {})}
            >
              <LogOut size={16} /> Sign out
            </button>
          </div>
        </aside>
        <div className="workspace-main">
          <header className="workspace-header">
            <div>
              <button
                className="icon-button sidebar-toggle"
                aria-label="Open navigation"
                onClick={() => setSidebar(true)}
              >
                <Menu size={20} />
              </button>
              <span className="header-section">Your learning space</span>
              <ChevronRight size={13} />
              <strong>{navigation.find((n) => n.id === tab)?.label}</strong>
            </div>
            <button
              className="live-refresh"
              disabled={locked}
              onClick={() => {
                if (session && tab === "teacher") void openSession(session.id);
                else void loadHome();
              }}
            >
              <RefreshCw size={14} /> Refresh saved records
            </button>
          </header>
          <main id="main" className="live-main">
            {error && (
              <div className="live-error" role="alert">
                <strong>Something needs your attention.</strong>
                <p>{error}</p>
                {recovery && (
                  <div>
                    <p>
                      {recovery.replay
                        ? "The outcome may be uncertain. Retry the exact saved submission; your input and submission ID are preserved."
                        : "Reload saved records before deciding what to do next. This action is not automatically repeated."}
                    </p>
                    {recovery.replay && (
                      <button
                        disabled={pending}
                        onClick={() => void runMutation(recovery.mutation)}
                      >
                        Retry same submission
                      </button>
                    )}
                    {!recovery.replay && (
                      <button
                        disabled={pending}
                        onClick={() => void reconcile()}
                      >
                        Reload current state
                      </button>
                    )}
                    {recovery.conflict && (
                      <button
                        disabled={pending}
                        onClick={() => {
                          setRecovery(null);
                          setError("");
                          setTab("history");
                        }}
                      >
                        Return to saved history
                      </button>
                    )}
                  </div>
                )}
              </div>
            )}
            {notice && (
              <div className="live-notice" role="status">
                {notice}
              </div>
            )}
            {(pending || loading) && (
              <p className="live-loading" role="status">
                <LoaderCircle className="spin" size={15} />
                {pending
                  ? "Saving your request. Please wait…"
                  : "Loading saved records…"}
              </p>
            )}
            {tab === "overview" && (
              <DashboardView
                dashboard={dashboard}
                onStart={() => navigate("subjects")}
                onSession={(id) => void openSession(id)}
              />
            )}
            {tab === "settings" && (
              <section className="live-page">
                <span className="eyebrow">YOUR WAY OF LEARNING</span>
                <h1>Learning preferences</h1>
                <p>
                  Update your context without changing any assessment evidence.
                </p>
                <ProfileForm profile={dashboard.profile} onSave={saveProfile} />
              </section>
            )}
            {tab === "progress" && (
              <ProgressView progress={dashboard.progress} />
            )}
            {(tab === "subjects" || tab === "assessments") && (
              <section className="live-page">
                <span className="eyebrow">
                  MATHEMATICS · A FOCUSED BEGINNING
                </span>
                <h1>
                  {tab === "subjects"
                    ? "Find your starting point."
                    : "Let practice provide the evidence."}
                </h1>
                <p>
                  {tab === "subjects"
                    ? "Start a focused session. Fractions includes authored teaching; all listed topics support deterministic assessment."
                    : "Choose a topic, explicitly assign an authored exercise, then submit your answer in the exercise panel."}
                </p>
                {topicPicker}
              </section>
            )}
            {tab === "history" && (
              <section className="live-page">
                <span className="eyebrow">YOUR QUESTIONS, KEPT IN CONTEXT</span>
                <h1>Learning history</h1>
                <p>
                  Open a saved session to read its conversation and assessment
                  feedback.
                </p>
                {sessions.length === 0 ? (
                  <div className="live-empty">
                    <History size={32} />
                    <h2>A fresh page, ready for you.</h2>
                    <p>
                      Your saved sessions will appear here after you start
                      learning.
                    </p>
                    <button
                      className="button button-blue"
                      onClick={() => navigate("subjects")}
                    >
                      Explore subjects
                    </button>
                  </div>
                ) : (
                  <div className="live-session-list">
                    {sessions.map((s) => (
                      <button
                        key={s.id}
                        disabled={locked}
                        onClick={() => void openSession(s.id)}
                      >
                        <BookOpen size={20} />
                        <span>
                          <strong>{s.title}</strong>
                          <small>
                            {s.topicCode} · {s.status} ·{" "}
                            {new Date(s.updatedAt).toLocaleDateString()}
                          </small>
                        </span>
                        <ArrowRight size={17} />
                      </button>
                    ))}
                  </div>
                )}
                {sessionCursor !== null && (
                  <button
                    className="live-outline"
                    disabled={locked}
                    onClick={() => void moreSessions()}
                  >
                    Load more sessions
                  </button>
                )}
              </section>
            )}
            {tab === "teacher" &&
              (!session ? (
                <section className="live-page">
                  <span className="eyebrow">ONE IDEA AT A TIME</span>
                  <h1>What would you like to understand?</h1>
                  <p>
                    Begin with fractions for guided authored teaching, or select
                    a topic for verified practice.
                  </p>
                  {topicPicker}
                </section>
              ) : (
                <div className="live-teacher">
                  <section className="live-conversation">
                    <div className="live-lesson-heading">
                      <span className="eyebrow">
                        MATHEMATICS / {chosenTopic?.name ?? session.topicCode}
                      </span>
                      <h1>{session.title}</h1>
                      <p>
                        {chosenTopic?.teachingSupported
                          ? "Authored fractions teaching. Clear sources, room for your questions."
                          : "Assessment session. Authored teaching is not available for this topic."}
                      </p>
                      <span className="live-session-state">
                        {session.status === "closed"
                          ? "Closed session · read only"
                          : "Saved learning session"}
                      </span>
                    </div>
                    <div
                      className="live-messages"
                      aria-label="Saved conversation"
                    >
                      {messages.length === 0 ? (
                        <div className="live-empty">
                          <Sparkles size={30} />
                          <h2>Understanding starts with a question.</h2>
                          <p>
                            {chosenTopic?.teachingSupported
                              ? "Ask about fractions, explore a worked example, or choose an exercise. Nothing is assessed until you explicitly submit an assigned answer."
                              : "Choose an authored exercise in the practice panel to begin."}
                          </p>
                        </div>
                      ) : (
                        messages.map((message) => (
                          <article
                            className={`live-message live-message-${message.role}`}
                            key={message.id}
                          >
                            <div className="live-message-label">
                              <span>
                                {message.role === "student"
                                  ? "You"
                                  : "MentorOS"}
                              </span>
                              {message.teaching && (
                                <span>
                                  {message.teaching.generationStatus ===
                                  "unavailable"
                                    ? "Teaching unavailable"
                                    : message.teaching.model ===
                                        "authored-fractions-v1"
                                      ? "Authored teaching"
                                      : "Teaching response"}
                                </span>
                              )}
                              <time dateTime={message.createdAt}>
                                {new Date(message.createdAt).toLocaleTimeString(
                                  [],
                                  { hour: "2-digit", minute: "2-digit" },
                                )}
                              </time>
                            </div>
                            <SafeMarkdown>{message.content}</SafeMarkdown>
                          </article>
                        ))
                      )}
                    </div>
                    {messageCursor !== null && (
                      <button
                        className="live-outline"
                        disabled={locked}
                        onClick={() => void moreMessages()}
                      >
                        Load more messages
                      </button>
                    )}
                    {session.status === "active" && (
                      <form
                        className="live-composer"
                        onSubmit={(event) => {
                          event.preventDefault();
                          if (
                            !draft.trim() ||
                            locked ||
                            !chosenTopic?.teachingSupported
                          )
                            return;
                          void runMutation({
                            kind: "message",
                            sessionId: session.id,
                            body: {
                              submissionId: crypto.randomUUID(),
                              expectedVersion: session.version,
                              message: draft,
                              requestedAction: action,
                            },
                          });
                        }}
                      >
                        <div>
                          <label htmlFor="teaching-action">
                            Learning action
                          </label>
                          <select
                            id="teaching-action"
                            disabled={locked || !chosenTopic?.teachingSupported}
                            value={action}
                            onChange={(event) =>
                              setAction(event.target.value as typeof action)
                            }
                          >
                            <option value="explain">Explain an idea</option>
                            <option value="worked_example">
                              Worked example
                            </option>
                            <option value="review_prerequisite">
                              Review a prerequisite
                            </option>
                            <option value="practice">
                              Explore practice (ungraded)
                            </option>
                            <option value="diagnose">
                              Explore a difficulty
                            </option>
                            <option
                              value="hint"
                              disabled={
                                !session.activeAssignment?.hintsAvailable
                              }
                            >
                              Hint for assigned exercise
                            </option>
                          </select>
                        </div>
                        <label htmlFor="teaching-message">Your question</label>
                        <textarea
                          id="teaching-message"
                          maxLength={4000}
                          rows={3}
                          disabled={locked || !chosenTopic?.teachingSupported}
                          value={draft}
                          onChange={(event) => setDraft(event.target.value)}
                          placeholder={
                            chosenTopic?.teachingSupported
                              ? "What would you like to understand?"
                              : "Teaching is unavailable here. Choose an exercise to practise."
                          }
                        />
                        <div>
                          <small>
                            Conversation is saved. Numeric chat is never graded.
                          </small>
                          <button
                            className="button button-blue"
                            disabled={
                              locked ||
                              !draft.trim() ||
                              (action === "hint" &&
                                !session.activeAssignment?.hintsAvailable) ||
                              !chosenTopic?.teachingSupported
                            }
                          >
                            Send question <ArrowRight size={16} />
                          </button>
                        </div>
                      </form>
                    )}
                  </section>
                  <aside
                    className="live-practice"
                    id="practice-panel"
                    aria-label="Practice and learning context"
                  >
                    <span className="eyebrow">YOUR LEARNING CONTEXT</span>
                    <h2>{chosenTopic?.name ?? session.topicCode}</h2>
                    <button
                      className="live-outline live-practice-toggle"
                      aria-expanded={practiceOpen}
                      aria-controls="practice-content"
                      onClick={() => setPracticeOpen((value) => !value)}
                    >
                      {practiceOpen
                        ? "Hide practice and context"
                        : "Show practice and context"}
                    </button>
                    <div
                      id="practice-content"
                      className="live-practice-content"
                      hidden={!practiceOpen}
                    >
                      <div className="live-evidence">
                        <ShieldCheck size={20} />
                        <strong>
                          {dashboard.progress.topics.find(
                            (t) => t.topicId === session.topicId,
                          )?.assessedAttempts
                            ? `Heuristic score ${dashboard.progress.topics.find((t) => t.topicId === session.topicId)?.score}`
                            : "Not assessed"}
                        </strong>
                        <p>
                          Only decisive verified attempts inform this heuristic.
                          Reading and conversation are not proof of mastery.
                        </p>
                      </div>
                      {turn?.assessment && (
                        <section className="live-feedback" role="status">
                          <span className="eyebrow">VERIFIED FEEDBACK</span>
                          <h3>
                            {turn.assessment.result === "correct"
                              ? "Correct"
                              : turn.assessment.result === "incorrect"
                                ? "Incorrect"
                                : "Ambiguous"}
                          </h3>
                          <p>{assessmentExplanation(turn.assessment.reason)}</p>
                          {turn.assessment.result === "ambiguous" && (
                            <p>
                              This answer did not update decisive counts or the
                              heuristic score.
                            </p>
                          )}
                          <small>
                            Verified authored exercise · saved attempt
                          </small>
                        </section>
                      )}
                      {session.activeAssignment ? (
                        <section className="live-active-exercise">
                          <span className="eyebrow">ASSIGNED EXERCISE</span>
                          <SafeMarkdown>
                            {session.activeAssignment.question}
                          </SafeMarkdown>
                          <p>
                            Hints used: {session.activeAssignment.hintsUsed}
                          </p>
                          {session.status === "active" && (
                            <form
                              onSubmit={(event) => {
                                event.preventDefault();
                                const assignment = session.activeAssignment;
                                if (!assignment || !answer.trim() || locked)
                                  return;
                                void runMutation({
                                  kind: "answer",
                                  exerciseId: assignment.exerciseId,
                                  body: {
                                    sessionId: session.id,
                                    assignmentId: assignment.id,
                                    submissionId: crypto.randomUUID(),
                                    expectedVersion: session.version,
                                    answer,
                                  },
                                });
                              }}
                            >
                              <label htmlFor="exercise-answer">
                                Your exercise answer
                              </label>
                              <input
                                id="exercise-answer"
                                maxLength={256}
                                value={answer}
                                disabled={locked}
                                onChange={(event) =>
                                  setAnswer(event.target.value)
                                }
                                autoComplete="off"
                              />
                              <button
                                className="button button-blue"
                                disabled={locked || !answer.trim()}
                              >
                                Submit exercise answer
                              </button>
                              <small>
                                Submitting consumes this assignment, including
                                an ambiguous answer.
                              </small>
                            </form>
                          )}
                        </section>
                      ) : session.status === "active" ? (
                        <section className="live-exercise-catalog">
                          <h3>Choose an authored exercise</h3>
                          <p>Assign a problem before submitting an answer.</p>
                          {exercises.map((exercise) => (
                            <article key={exercise.id}>
                              <SafeMarkdown>{exercise.question}</SafeMarkdown>
                              <span>
                                Difficulty {exercise.difficulty} ·{" "}
                                {exercise.hintsAvailable
                                  ? "Hints available"
                                  : "No hints"}
                              </span>
                              <button
                                className="live-outline"
                                disabled={locked}
                                onClick={() =>
                                  void runMutation({
                                    kind: "assign",
                                    sessionId: session.id,
                                    body: {
                                      exerciseId: exercise.id,
                                      expectedVersion: session.version,
                                    },
                                  })
                                }
                              >
                                Assign this exercise
                              </button>
                            </article>
                          ))}
                        </section>
                      ) : (
                        <p>
                          This session is closed. Start a new session to
                          continue practising.
                        </p>
                      )}
                      {turn?.nextAction && (
                        <div className="live-recommendation">
                          <h3>Suggested next step</h3>
                          <p>{nextStepExplanation(turn.nextAction.reason)}</p>
                          <small>
                            Recommendation only. No exercise is assigned
                            automatically.
                          </small>
                        </div>
                      )}
                      {session.status === "active" && (
                        <button
                          className="live-text-button"
                          disabled={locked}
                          onClick={() => {
                            if (
                              window.confirm(
                                "Close this session? Its history will remain available, and new messages will require a new session.",
                              )
                            )
                              void runMutation({
                                kind: "close",
                                sessionId: session.id,
                                body: { expectedVersion: session.version },
                              });
                          }}
                        >
                          Close learning session
                        </button>
                      )}
                      <button
                        className="live-text-button"
                        disabled={locked}
                        onClick={() => navigate("history")}
                      >
                        <ArrowLeft size={14} /> All learning history
                      </button>
                    </div>
                  </aside>
                </div>
              ))}
          </main>
        </div>
      </div>
    </div>
  );
}
