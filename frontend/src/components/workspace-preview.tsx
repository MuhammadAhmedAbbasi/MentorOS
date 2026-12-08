"use client";
import Link from "next/link";
import { useCallback, useRef, useState } from "react";
import { usePanelFocus } from "@/lib/use-panel-focus";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUp,
  ArrowUpRight,
  BookOpen,
  ChartNoAxesCombined,
  Check,
  ChevronRight,
  CircleHelp,
  Compass,
  Layers3,
  Menu,
  MessageSquare,
  PanelLeftClose,
  PanelRightClose,
  Plus,
  Settings2,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { Brand } from "./brand";
import { SafeMarkdown } from "./safe-markdown";

type PreviewTab = "teacher" | "overview" | "progress";
const demos = {
  explain: {
    title: "Same whole. Different pieces.",
    text: "A fraction describes **equal-sized parts of a whole**. The denominator tells you how many equal parts make the whole.\n\nRewrite a fraction by multiplying its numerator and denominator by the same number:\n\n$$\\frac{1}{2} = \\frac{2}{4}$$\n\nThe pieces get smaller, but the amount stays the same. What do you notice about the shaded areas?",
  },
  example: {
    title: "A different way to see it.",
    text: "Imagine folding a sheet of paper in half. Shade one half. Now fold it in half again.\n\nThere are **four equal pieces**, and two of them are shaded. You haven’t added any shaded area.\n\n$$\\frac{1}{2} = \\frac{2}{4}$$\n\n**Try explaining it in your own words.** Why do the two fractions describe the same amount?",
  },
  prerequisite: {
    title: "A quick step back can help.",
    text: "Before combining fractions, think about what addition means. Two counters and three counters make five counters.\n\n$$2 + 3 = 5$$\n\nFor fractions, a common denominator names the **same kind of equal-sized part**. We combine counts only when the parts match.",
  },
};

export function WorkspacePreview() {
  const [tab, setTab] = useState<PreviewTab>("teacher");
  const [lesson, setLesson] = useState<keyof typeof demos>("explain");
  const [sidebar, setSidebar] = useState(false);
  const [context, setContext] = useState(false);
  const [draft, setDraft] = useState("");
  const [notice, setNotice] = useState("");
  const [showExercise, setShowExercise] = useState(false);
  const sidebarRef = useRef<HTMLElement>(null);
  const contextRef = useRef<HTMLElement>(null);
  const closeSidebar = useCallback(() => setSidebar(false), []);
  const closeContext = useCallback(() => setContext(false), []);
  usePanelFocus(sidebarRef, sidebar, "(max-width: 740px)", closeSidebar);
  usePanelFocus(contextRef, context, "(max-width: 980px)", closeContext);
  const current = demos[lesson];
  const navigate = (value: PreviewTab) => {
    setTab(value);
    setSidebar(false);
    setNotice("");
  };
  return (
    <div className="workspace">
      <div className="demo-banner">
        <span>
          <span className="demo-pip" /> INTERACTIVE DESIGN PREVIEW{" "}
          <span className="demo-banner-extra">
            · Illustrative content. No student data or progress.
          </span>
        </span>
        <Link href="/">
          Back to MentorOS <ArrowUpRight size={13} />
        </Link>
      </div>
      <div className="workspace-body">
        {sidebar && (
          <button
            aria-label="Close navigation"
            className="panel-overlay"
            onClick={() => setSidebar(false)}
          />
        )}
        <aside
          ref={sidebarRef}
          aria-label="Learning navigation"
          className={`workspace-sidebar ${sidebar ? "is-open" : ""}`}
        >
          <div className="workspace-brand">
            <Brand />
            <button
              onClick={() => setSidebar(false)}
              className="icon-button mobile-only"
              aria-label="Close sidebar"
            >
              <PanelLeftClose size={18} />
            </button>
          </div>
          <button
            className="new-session-button"
            onClick={() => {
              navigate("teacher");
              setLesson("explain");
              setNotice(
                "This demonstration resets the view only. Live session creation follows design approval.",
              );
            }}
          >
            <Plus size={16} /> New learning session <span>↗</span>
          </button>
          <span className="sidebar-label">WORKSPACE</span>
          <nav aria-label="Workspace preview">
            <button
              className={tab === "overview" ? "active" : ""}
              onClick={() => navigate("overview")}
            >
              <Compass size={17} /> Overview
            </button>
            <button
              className={tab === "teacher" ? "active" : ""}
              onClick={() => navigate("teacher")}
            >
              <Sparkles size={17} /> AI Teacher{" "}
              <span className="nav-pill">Preview</span>
            </button>
            <button
              onClick={() => {
                navigate("teacher");
                setSidebar(false);
                setContext(true);
                setNotice(
                  "This preview explores Fractions. The current mathematics catalog also supports arithmetic and basic algebra assessment.",
                );
              }}
            >
              <BookOpen size={17} /> Subjects
            </button>
            <button
              className={tab === "progress" ? "active" : ""}
              onClick={() => navigate("progress")}
            >
              <ChartNoAxesCombined size={17} /> My progress
            </button>
          </nav>
          <div className="sidebar-history">
            <span className="sidebar-label">ILLUSTRATIVE SESSION</span>
            <button
              className="session-preview"
              onClick={() => navigate("teacher")}
            >
              <MessageSquare size={14} />
              <span>
                Making sense of fractions<small>Mathematics · preview</small>
              </span>
              <span className="session-dot" />
            </button>
          </div>
          <div className="sidebar-bottom">
            <div className="learning-note">
              <Layers3 size={18} />
              <strong>A space for your pace.</strong>
              <p>
                Ask, explore, and practise.
                <br />
                Understanding comes first.
              </p>
            </div>
            <Link href="/sign-in">
              <span className="avatar">m</span>
              <span>
                Make this space yours<small>Connect to your account</small>
              </span>
              <ArrowUpRight size={15} />
            </Link>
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
                <Menu size={19} />
              </button>
              <span className="header-section">Your learning space</span>
              <ChevronRight size={13} />
              <strong>
                {tab === "teacher"
                  ? "AI Teacher"
                  : tab === "overview"
                    ? "Overview"
                    : "My progress"}
              </strong>
            </div>
            <div className="workspace-header-actions">
              <span>
                <i /> A focused place to learn
              </span>
              <button
                className="icon-button"
                aria-label="About this preview"
                onClick={() =>
                  setNotice(
                    "Design preview only. Lessons here are illustrative and no interaction is saved. Java integration foundations are available separately.",
                  )
                }
              >
                <CircleHelp size={18} />
              </button>
              <button
                className="icon-button context-toggle"
                onClick={() => setContext(!context)}
                aria-label="Toggle learning details"
              >
                <Settings2 size={18} />
              </button>
            </div>
          </header>
          <main
            id="main"
            className={`workspace-content ${tab !== "teacher" ? "overview-content" : ""}`}
          >
            {notice && (
              <div className="workspace-notice" role="status">
                <span>{notice}</span>
                <button
                  aria-label="Dismiss notice"
                  className="icon-button"
                  onClick={() => setNotice("")}
                >
                  <X size={14} />
                </button>
              </div>
            )}
            {tab === "teacher" ? (
              <div className="teacher-layout">
                <div className="teacher-center">
                  <div className="lesson-heading">
                    <div className="lesson-breadcrumb">
                      <BookOpen size={14} />
                      <span>Mathematics</span>
                      <ChevronRight size={12} />
                      <span>Fractions</span>
                    </div>
                    <div className="lesson-title-row">
                      <div>
                        <span className="eyebrow light-muted">
                          A LITTLE EXPLORATION GOES A LONG WAY
                        </span>
                        <h1>
                          Let’s make the <em>pieces fit.</em>
                        </h1>
                      </div>
                      <span className="session-tag">
                        <i /> Fractions session
                      </span>
                    </div>
                  </div>
                  <div className="conversation">
                    <div className="conversation-date">
                      <span />
                      ILLUSTRATIVE CONVERSATION
                      <span />
                    </div>
                    <div className="preview-student">
                      <div className="student-avatar">S</div>
                      <div>
                        <span className="message-author">
                          Student <small>Preview</small>
                        </span>
                        <p>Why is one half the same as two quarters?</p>
                      </div>
                    </div>
                    <article className="assistant-message">
                      <div className="assistant-avatar">
                        <Brand />
                      </div>
                      <div className="assistant-content">
                        <span className="message-author">
                          MentorOS{" "}
                          <span className="authored-label">
                            <ShieldCheck size={12} /> Authored-style
                            illustration
                          </span>
                        </span>
                        <h2>{current.title}</h2>
                        <SafeMarkdown>{current.text}</SafeMarkdown>
                        <div className="fraction-lab">
                          <div className="fraction-bar-label">
                            ONE WHOLE, TWO WAYS
                          </div>
                          <div className="fraction-lab-row">
                            <div className="fraction-bar two">
                              <span />
                              <span />
                            </div>
                            <span>1 / 2</span>
                          </div>
                          <div className="fraction-lab-row">
                            <div className="fraction-bar four">
                              <span />
                              <span />
                              <span />
                              <span />
                            </div>
                            <span>2 / 4</span>
                          </div>
                          <div className="fraction-lab-caption">
                            <Check size={13} /> The same amount is shaded.
                          </div>
                        </div>
                        <div className="response-footer">
                          <span>
                            <BookOpen size={12} /> Concept preview · not a live
                            model response
                          </span>
                        </div>
                      </div>
                    </article>
                    <div className="lesson-bridge">
                      <span className="bridge-line" />
                      <span>Curiosity is a good starting point.</span>
                      <span className="bridge-line" />
                    </div>
                  </div>
                  <div className="composer-area">
                    <div
                      className="suggestions"
                      aria-label="Illustrative learning actions"
                    >
                      <button
                        className={lesson === "example" ? "selected" : ""}
                        onClick={() => {
                          setLesson("example");
                          setNotice(
                            "Showing a prepared illustration. No AI request was made.",
                          );
                        }}
                      >
                        <Sparkles size={13} /> See another perspective
                      </button>
                      <button
                        className={lesson === "prerequisite" ? "selected" : ""}
                        onClick={() => {
                          setLesson("prerequisite");
                          setNotice(
                            "Showing a prepared prerequisite illustration. No learning evidence is created.",
                          );
                        }}
                      >
                        <ArrowLeft size={13} /> Take a step back
                      </button>
                    </div>
                    <form
                      className="message-composer"
                      onSubmit={(event) => {
                        event.preventDefault();
                        if (draft.trim())
                          setNotice(
                            "Your draft stays here. This design preview does not send messages or create learning records. Connect to Java through the sign-in foundation, or review this design to proceed with the live workspace.",
                          );
                      }}
                    >
                      <label htmlFor="preview-message" className="sr-only">
                        Your question in the design preview
                      </label>
                      <textarea
                        id="preview-message"
                        value={draft}
                        onChange={(event) => setDraft(event.target.value)}
                        placeholder="What would you like to understand?"
                        maxLength={4000}
                        rows={2}
                      />
                      <div>
                        <span>
                          <span className="composer-context">
                            <BookOpen size={12} /> Fractions
                          </span>
                          <small>Preview · messages are not sent</small>
                        </span>
                        <button
                          type="submit"
                          className="send-button"
                          aria-label="Try preview composer"
                          disabled={!draft.trim()}
                        >
                          <ArrowUp size={18} />
                        </button>
                      </div>
                    </form>
                    <p className="composer-footnote">
                      Space to ask. Room to understand.{" "}
                      <span>
                        Nothing in this preview changes your progress.
                      </span>
                    </p>
                  </div>
                </div>
                <aside
                  ref={contextRef}
                  aria-label="Learning details"
                  className={`learning-details ${context ? "is-open" : ""}`}
                >
                  <div className="details-heading">
                    <span>YOUR LEARNING CONTEXT</span>
                    <button
                      className="icon-button context-close"
                      aria-label="Close learning details"
                      onClick={() => setContext(false)}
                    >
                      <PanelRightClose size={16} />
                    </button>
                  </div>
                  <div className="topic-card">
                    <span className="topic-symbol">
                      <span>½</span>
                      <i />
                    </span>
                    <span className="topic-overline">MATHEMATICS</span>
                    <h2>Fractions</h2>
                    <p>
                      Different parts.
                      <br />
                      The same big picture.
                    </p>
                    <div className="topic-status">
                      <span /> Authored teaching available
                    </div>
                  </div>
                  <div className="details-section">
                    <h3>
                      <Compass size={15} /> The focus
                    </h3>
                    <p>
                      Explore equivalent fractions and why the size of each
                      piece matters.
                    </p>
                    <div className="focus-tags">
                      <span>Equal parts</span>
                      <span>Equivalence</span>
                    </div>
                  </div>
                  <div className="details-section">
                    <h3>
                      <ShieldCheck size={15} /> Evidence, not assumptions
                    </h3>
                    <div className="not-assessed">
                      <span>Topic progress</span>
                      <strong>
                        Not assessed <span>—</span>
                      </strong>
                    </div>
                    <p>
                      Reading an explanation isn’t proof of mastery. Verified
                      exercises provide the evidence.
                    </p>
                  </div>
                  <div className="practice-card">
                    <div>
                      <span className="eyebrow light-muted">
                        PUT AN IDEA TO WORK
                      </span>
                      <BookOpen size={16} />
                    </div>
                    <h3>
                      Ready to try
                      <br />a small exercise?
                    </h3>
                    <p>Choose an authored problem when you feel ready.</p>
                    <button
                      onClick={() => setShowExercise(!showExercise)}
                      aria-expanded={showExercise}
                    >
                      {showExercise
                        ? "Hide exercise preview"
                        : "Explore practice"}
                      <ArrowRight size={15} />
                    </button>
                    {showExercise && (
                      <div className="exercise-demo">
                        <strong>Illustrative exercise</strong>
                        <p>Calculate 1/4 + 1/4.</p>
                        <small>
                          No assignment is created. Live assessment follows
                          design approval.
                        </small>
                      </div>
                    )}
                  </div>
                  <div className="details-footnote">
                    <ShieldCheck size={15} />
                    <span>
                      Your questions and learning history belong in your own
                      space.
                    </span>
                  </div>
                </aside>
              </div>
            ) : (
              <div className="overview-preview">
                <span className="eyebrow light-muted">
                  YOUR NEXT CHAPTER STARTS HERE
                </span>
                <h1>
                  {tab === "overview" ? (
                    <>
                      A fresh page.
                      <br />
                      <em>Full of possibilities.</em>
                    </>
                  ) : (
                    <>
                      Understanding grows
                      <br />
                      <em>from evidence.</em>
                    </>
                  )}
                </h1>
                <p>
                  {tab === "overview"
                    ? "No fictional streaks. No made-up achievements. Your real learning space will begin with your questions."
                    : "This visual preview has no assessment records. In your own workspace, verified attempts will inform a transparent heuristic progress score."}
                </p>
                <div className="overview-empty">
                  <span className="empty-illustration">
                    <BookOpen size={38} strokeWidth={1} />
                    <Plus size={17} />
                  </span>
                  <h2>
                    {tab === "overview"
                      ? "Every learning journey starts somewhere."
                      : "Not assessed yet."}
                  </h2>
                  <p>
                    {tab === "overview"
                      ? "Begin with fractions. Explore one idea, ask one question, then decide what to practise."
                      : "A score appears only after an explicit, verified exercise. Conversation activity never stands in for understanding."}
                  </p>
                  <button
                    className="button button-blue"
                    onClick={() => navigate("teacher")}
                  >
                    Explore the teacher preview <ArrowRight size={16} />
                  </button>
                </div>
                <div className="overview-caption">
                  <ShieldCheck size={16} />
                  <span>
                    Design preview · these are intentional empty states, not a
                    live account.
                  </span>
                </div>
              </div>
            )}
          </main>
        </div>
      </div>
    </div>
  );
}
