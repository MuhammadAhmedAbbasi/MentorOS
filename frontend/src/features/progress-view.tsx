import { BookOpen, ShieldCheck } from "lucide-react";
import type { Schema } from "@/services/api";

export function ProgressView({
  progress,
}: {
  progress: Schema["ProgressView"];
}) {
  return (
    <section className="live-progress live-panel">
      <div className="live-page-heading">
        <span className="eyebrow">UNDERSTANDING NEEDS EVIDENCE</span>
        <h1>
          See the work.
          <br />
          <em>Understand your progress.</em>
        </h1>
        <p>
          Only explicitly assigned, verified exercises inform these records. The
          heuristic score is a learning signal, not certified mastery or a
          calibrated probability.
        </p>
      </div>
      <dl className="live-attempt-summary">
        <div>
          <dt>Total attempts</dt>
          <dd>{progress.totalAttempts}</dd>
        </div>
        <div>
          <dt>Correct</dt>
          <dd>{progress.correctAttempts}</dd>
        </div>
        <div>
          <dt>Incorrect</dt>
          <dd>{progress.incorrectAttempts}</dd>
        </div>
        <div>
          <dt>Ambiguous</dt>
          <dd>{progress.ambiguousAttempts}</dd>
        </div>
      </dl>
      {progress.totalAttempts === 0 && (
        <div className="live-progress-empty">
          <BookOpen size={26} strokeWidth={1.3} />
          <div>
            <h2>Not assessed yet.</h2>
            <p>
              Start a learning session and explicitly choose an authored
              exercise when you feel ready. There is no score to interpret yet.
            </p>
          </div>
        </div>
      )}
      <div className="live-section-heading">
        <h2>Topic evidence</h2>
        <span>Recorded exercise evidence</span>
      </div>
      {progress.topics.length ? (
        <div className="live-topic-progress">
          {progress.topics.map((topic) => (
            <article key={topic.topicId}>
              <div>
                <h3>{topic.topicName}</h3>
                <p>
                  {topic.assessedAttempts === 0
                    ? "No decisive assessment evidence recorded."
                    : `${topic.assessedAttempts} decisive ${topic.assessedAttempts === 1 ? "attempt" : "attempts"} recorded.`}
                </p>
              </div>
              <div className="live-topic-score">
                <strong>
                  {topic.assessedAttempts === 0 ? "Not assessed" : topic.score}
                </strong>
                <span>
                  {topic.assessedAttempts === 0
                    ? "A score needs evidence"
                    : `Heuristic score · ${topic.policyVersion}`}
                </span>
              </div>
              {topic.lastAttemptAt && (
                <time dateTime={topic.lastAttemptAt}>
                  Last attempt:{" "}
                  {new Date(topic.lastAttemptAt).toLocaleDateString(undefined, {
                    month: "short",
                    day: "numeric",
                    year: "numeric",
                  })}
                </time>
              )}
            </article>
          ))}
        </div>
      ) : (
        <p className="live-no-records">No topic evidence is available yet.</p>
      )}
      <p className="live-evidence-explanation">
        <ShieldCheck size={19} /> Ambiguous answers remain in attempt history
        but do not change decisive attempt counts or the heuristic score.
        Reading an explanation does not create assessment evidence.
      </p>
    </section>
  );
}
