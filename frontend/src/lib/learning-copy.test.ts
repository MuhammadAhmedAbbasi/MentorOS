import assert from "node:assert/strict";
import test from "node:test";
import { assessmentExplanation, nextStepExplanation } from "./learning-copy";
test("feedback explains authoritative reasons without exposing unknown internal text", () => {
  assert.match(
    assessmentExplanation("equivalent"),
    /mathematically equivalent/,
  );
  assert.match(assessmentExplanation("unsupported_input"), /supported form/);
  assert.doesNotMatch(
    assessmentExplanation("private detector expression"),
    /private|detector/,
  );
  assert.equal(typeof assessmentExplanation("__proto__"), "string");
  assert.equal(typeof nextStepExplanation("constructor"), "string");
});
test("ambiguous recommendation still requires an explicit new assignment", () => {
  assert.match(
    nextStepExplanation("clarify_ambiguous_answer"),
    /Assign an exercise/,
  );
  assert.doesNotMatch(
    nextStepExplanation("correct_with_high_mastery"),
    /mastery|certified|automatically/i,
  );
});
