const feedback: Record<string, string> = {
  equivalent:
    "Your answer is mathematically equivalent to the expected result.",
  not_equivalent:
    "Your answer was verified as different from the expected result.",
  unsupported_input: "This answer could not be evaluated in a supported form.",
  timeout: "Verification took too long to reach a result.",
  resource_limit:
    "The verifier could not finish this attempt within its limits.",
  worker_failure: "The verifier could not finish this attempt.",
};
export function assessmentExplanation(reason: string) {
  return (
    (Object.hasOwn(feedback, reason) ? feedback[reason] : undefined) ??
    "The verifier returned the result shown above."
  );
}
const suggestions: Record<string, string> = {
  clarify_ambiguous_answer:
    "Use a supported answer form, such as a fraction or a simple expression. Assign an exercise before submitting another answer.",
  explicit_student_request: "Continue with the learning action you selected.",
  prerequisite_evidence_gap:
    "Review a prerequisite before working further on this topic.",
  repeated_error_pattern_evidence:
    "Explore a worked example before trying another problem.",
  incorrect_needs_explanation:
    "Review an explanation before trying another authored exercise.",
  correct_with_high_mastery: "Consider moving on when you feel ready.",
  correct_needs_independent_practice:
    "Try another authored exercise independently.",
  no_evaluated_evidence:
    "Start with a question, then choose an authored exercise when you are ready.",
  continue_selected_action: "Continue with the current learning action.",
  unsupported_intent: "Choose one of the supported learning actions.",
};
export function nextStepExplanation(reason: string) {
  return (
    (Object.hasOwn(suggestions, reason) ? suggestions[reason] : undefined) ??
    "Review your current learning action and choose how you would like to continue."
  );
}
