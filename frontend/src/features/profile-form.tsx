"use client";

import { useRef, useState } from "react";
import { ArrowRight, Check, LoaderCircle, ShieldCheck } from "lucide-react";
import { ApiError, type Schema } from "@/services/api";
import { validateProfile, type FieldErrors } from "@/lib/validation";

export function ProfileForm({
  profile,
  onSave,
  initial = false,
}: {
  profile: Schema["ProfileView"];
  onSave: (patch: Schema["ProfilePatch"]) => Promise<void>;
  initial?: boolean;
}) {
  const [level, setLevel] = useState(profile.educationalLevel ?? "");
  const [goals, setGoals] = useState(profile.learningGoals);
  const [subjects, setSubjects] = useState(
    profile.subjectsOfInterest.join(", "),
  );
  const [preferences, setPreferences] = useState(profile.learningPreferences);
  const [fields, setFields] = useState<FieldErrors>({});
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [pending, setPending] = useState(false);
  const inFlight = useRef(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (inFlight.current) return;
    const patch: Schema["ProfilePatch"] = {
      educationalLevel: level.trim() ? level : null,
      learningGoals: goals,
      subjectsOfInterest: subjects.trim()
        ? subjects.split(",").map((subject) => subject.trim())
        : [],
      learningPreferences: preferences,
      onboardingComplete: initial ? true : profile.onboardingComplete,
    };
    const validation = validateProfile(patch);
    setFields(validation);
    setSaved(false);
    setError("");
    if (Object.keys(validation).length) return;
    inFlight.current = true;
    setPending(true);
    try {
      await onSave(patch);
      setSaved(true);
    } catch (failure) {
      setError(
        failure instanceof ApiError
          ? `${failure.message}${failure.requestId ? ` Support reference: ${failure.requestId}` : ""}`
          : "Your preferences could not be saved. Your input is still here; please try again.",
      );
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  }

  return (
    <section className="live-profile live-panel">
      <div className="live-page-heading">
        <span className="eyebrow">
          {initial ? "A USEFUL STARTING POINT" : "YOUR LEARNING PREFERENCES"}
        </span>
        <h1>
          {initial ? (
            <>
              Make this space <em>yours.</em>
            </>
          ) : (
            <>
              A little context.
              <br />
              <em>Your own way.</em>
            </>
          )}
        </h1>
        <p>
          {initial
            ? "Tell us what you would like to learn and how you like to approach it. You can change these preferences later."
            : "Keep your learning context up to date. These preferences help describe your goals; they are never evidence of mastery."}
        </p>
      </div>
      <form className="live-profile-form" onSubmit={submit} noValidate>
        <fieldset disabled={pending}>
          <legend className="sr-only">Learning profile</legend>
          <div className="live-field">
            <label htmlFor="education-level">
              Educational level <span>Optional</span>
            </label>
            <input
              id="education-level"
              value={level}
              onChange={(event) => setLevel(event.target.value)}
              maxLength={80}
              placeholder="For example, secondary school"
              aria-invalid={!!fields.educationalLevel}
              aria-describedby="education-help"
            />
            <small id="education-help">
              {fields.educationalLevel ??
                "Use your own words, or leave this blank."}
            </small>
          </div>
          <div className="live-field">
            <label htmlFor="learning-goals">
              What would you like to work toward?
            </label>
            <textarea
              id="learning-goals"
              value={goals}
              onChange={(event) => setGoals(event.target.value)}
              maxLength={1000}
              rows={3}
              placeholder="For example, feel more confident with fractions"
              aria-invalid={!!fields.learningGoals}
              aria-describedby="goals-help"
            />
            <small id="goals-help">
              {fields.learningGoals ??
                "Up to 1,000 characters. Share only what is useful for your learning."}
            </small>
          </div>
          <div className="live-field">
            <label htmlFor="subjects-interest">
              Subjects you are interested in
            </label>
            <input
              id="subjects-interest"
              value={subjects}
              onChange={(event) => setSubjects(event.target.value)}
              placeholder="Mathematics"
              aria-invalid={!!fields.subjectsOfInterest}
              aria-describedby="subjects-help"
            />
            <small id="subjects-help">
              {fields.subjectsOfInterest ??
                "Separate subjects with commas, up to 20. The current learning catalog is mathematics."}
            </small>
          </div>
          <div className="live-field">
            <label htmlFor="learning-preferences">
              How do you like to learn?
            </label>
            <textarea
              id="learning-preferences"
              value={preferences}
              onChange={(event) => setPreferences(event.target.value)}
              maxLength={1000}
              rows={3}
              placeholder="For example, small steps and worked examples"
              aria-invalid={!!fields.learningPreferences}
              aria-describedby="preferences-help"
            />
            <small id="preferences-help">
              {fields.learningPreferences ??
                "Up to 1,000 characters. These are preferences, not an assessment."}
            </small>
          </div>
        </fieldset>
        {error && (
          <div className="live-form-error" role="alert">
            {error}
          </div>
        )}
        {saved && (
          <p className="live-save-status" role="status">
            <Check size={16} /> Your preferences are saved.
          </p>
        )}
        <div className="live-form-footer">
          <p>
            <ShieldCheck size={17} /> Saved to your own student profile.
          </p>
          <button
            type="submit"
            className="button button-blue"
            disabled={pending}
          >
            {pending ? (
              <>
                <LoaderCircle size={17} className="spin" /> Saving preferences…
              </>
            ) : (
              <>
                {initial ? "Save and start learning" : "Save preferences"}
                <ArrowRight size={17} />
              </>
            )}
          </button>
        </div>
      </form>
    </section>
  );
}
