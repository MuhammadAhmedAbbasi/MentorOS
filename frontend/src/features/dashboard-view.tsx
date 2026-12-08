"use client";

import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Clock3,
  Compass,
  ShieldCheck,
} from "lucide-react";
import type { Schema } from "@/services/api";

export function DashboardView({
  dashboard,
  onStart,
  onSession,
}: {
  dashboard: Schema["DashboardView"];
  onStart: () => void;
  onSession: (id: string) => void;
}) {
  return (
    <section className="live-dashboard live-panel">
      <div className="live-page-heading live-heading-action">
        <div>
          <span className="eyebrow">YOUR SPACE TO UNDERSTAND</span>
          <h1>
            One idea at a time.
            <br />
            <em>A little further.</em>
          </h1>
          <p>
            {dashboard.recentSessions.length
              ? "Pick up a conversation, revisit an idea, or take your next small step."
              : "Your learning space starts with a question. Choose a topic and explore it at your own pace."}
          </p>
        </div>
        <button className="button button-blue" onClick={onStart}>
          Start learning <ArrowUpRight size={17} />
        </button>
      </div>
      <div
        className="live-summary"
        aria-label="Your recorded learning activity"
      >
        <div>
          <span>Recent sessions</span>
          <strong>
            {dashboard.recentSessions.length}
            {dashboard.recentSessions.length ? <small> recent</small> : null}
          </strong>
        </div>
        <div>
          <span>Assessment attempts</span>
          <strong>{dashboard.progress.totalAttempts}</strong>
        </div>
        <div>
          <span>Available subjects</span>
          <strong>{dashboard.subjects.length}</strong>
        </div>
      </div>
      <div className="live-dashboard-columns">
        <div>
          <div className="live-section-heading">
            <h2>
              <Clock3 size={19} /> Your recent conversations
            </h2>
            <span>Saved learning history</span>
          </div>
          {dashboard.recentSessions.length ? (
            <div className="live-session-list">
              {dashboard.recentSessions.map((session) => (
                <button
                  key={session.id}
                  className="live-session-row"
                  onClick={() => onSession(session.id)}
                >
                  <span className="live-session-icon">
                    <BookOpen size={20} />
                  </span>
                  <span>
                    <strong>
                      {session.title || "Untitled learning session"}
                    </strong>
                    <small>
                      {session.topicCode.replaceAll("_", " ")} ·{" "}
                      {session.status === "closed" ? "Closed" : "Open"} ·{" "}
                      <time dateTime={session.updatedAt}>
                        {new Date(session.updatedAt).toLocaleDateString(
                          undefined,
                          { month: "short", day: "numeric", year: "numeric" },
                        )}
                      </time>
                    </small>
                  </span>
                  <ArrowUpRight size={19} />
                </button>
              ))}
            </div>
          ) : (
            <div className="live-empty">
              <span className="live-empty-icon">
                <BookOpen size={33} strokeWidth={1.3} />
              </span>
              <h3>
                A fresh page.
                <br />
                <em>Full of possibilities.</em>
              </h3>
              <p>
                No conversations yet. Begin with fractions and bring a question
                you would like to understand.
              </p>
              <button className="live-text-action" onClick={onStart}>
                Explore the learning catalog <ArrowRight size={17} />
              </button>
            </div>
          )}
        </div>
        <aside className="live-starting-point">
          <span className="eyebrow">
            <Compass size={15} /> A GOOD PLACE TO BEGIN
          </span>
          <h2>
            A stronger foundation
            <br />
            <em>starts small.</em>
          </h2>
          <p>
            The current mathematics catalog offers authored fractions teaching
            and deterministic exercises in fractions, arithmetic, and basic
            algebra.
          </p>
          <div className="live-subjects">
            {dashboard.subjects.map((subject) => (
              <span key={subject.id}>
                <BookOpen size={16} /> {subject.name}
              </span>
            ))}
          </div>
          <button onClick={onStart} className="live-text-action">
            Choose a topic <ArrowRight size={17} />
          </button>
          <div className="live-evidence-note">
            <ShieldCheck size={18} />
            <p>
              Progress comes from explicit, verified exercise attempts.
              Conversations and preferences do not count as proof of
              understanding.
            </p>
          </div>
        </aside>
      </div>
      {dashboard.recommendation !== null && (
        <section className="live-recommendation">
          <h2>Learning recommendation</h2>
          <p>{dashboard.recommendation}</p>
        </section>
      )}
    </section>
  );
}
