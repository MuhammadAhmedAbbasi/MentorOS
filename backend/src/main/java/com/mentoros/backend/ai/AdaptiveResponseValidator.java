package com.mentoros.backend.ai;

import com.fasterxml.jackson.databind.JsonNode;
import com.mentoros.backend.common.ApiException;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;

/** Validates the existing v1 calculation boundary before any proposal can reach storage. */
final class AdaptiveResponseValidator {
    private static final Set<String> ACTIONS = Set.of("explain", "diagnose", "practice", "hint",
            "review_prerequisite", "worked_example", "advance", "fallback");
    private static final Set<String> RESULTS = Set.of("correct", "incorrect", "ambiguous");
    private static final Set<String> REASONS = Set.of("equivalent", "not_equivalent", "unsupported_input",
            "timeout", "resource_limit", "worker_failure");
    private static final Set<String> PATTERNS = Set.of("add_numerators_and_denominators", "partial_distribution");

    private AdaptiveResponseValidator() {}

    static void validate(JsonNode request, JsonNode result) {
        try { validateResult(request, result); }
        catch (RuntimeException exception) { throw new ApiException(502, "ai_invalid_response"); }
    }

    private static void validateResult(JsonNode request, JsonNode result) {
        fields(result, "student_id session_id subject_code contract_version request_id snapshot_version persistence "
                + "route diagnostic_signal decision topic_code assessment event_proposals teaching_response "
                + "mastery_proposal misconception_analysis next_action");
        envelope(request, result);
        for (String key : Set.of("student_id", "session_id", "subject_code", "topic_code")) same(request, result, key);
        JsonNode decision = result.path("decision");
        fields(decision, "action reason status");
        oneOf(decision, "action", ACTIONS);
        text(decision, "reason", 1, 256);
        oneOf(decision, "status", Set.of("decision_only", "assessment_unavailable", "missing_active_exercise",
                "unsupported_intent", "evaluated"));
        if (!result.path("diagnostic_signal").isNull()) {
            oneOf(result, "diagnostic_signal", Set.of("unknown", "low", "medium", "high"));
        }
        JsonNode next = result.path("next_action");
        fields(next, "action reason topic_code basis assignment_status planner_version");
        oneOf(next, "action", ACTIONS);
        oneOf(next, "reason", Set.of("clarify_ambiguous_answer", "prerequisite_evidence_gap", "explicit_student_request",
                "repeated_error_pattern_evidence", "incorrect_needs_explanation", "correct_with_high_mastery",
                "correct_needs_independent_practice", "no_evaluated_evidence", "continue_selected_action", "unsupported_intent"));
        same(request, next, "topic_code");
        oneOf(next, "basis", Set.of("authorized_snapshot", "proposed_learning"));
        equal(next, "assignment_status", "recommendation_only");
        equal(next, "planner_version", "adaptive-rules-v1");
        boolean answer = request.path("intent").asText().equals("answer");
        equal(result, "route", answer ? "answer" : "conversation");
        if (answer) {
            equal(decision, "status", "evaluated");
            check(result.path("teaching_response").isNull());
            assessment(request, result);
        } else {
            check(result.path("assessment").isNull() && result.path("mastery_proposal").isNull()
                    && result.path("misconception_analysis").isNull());
            array(result.path("event_proposals"), 0);
            if (request.path("generate_teaching").asBoolean(true)) teaching(request, result.path("teaching_response"));
            else check(result.path("teaching_response").isNull());
        }
    }

    private static void teaching(JsonNode request, JsonNode teaching) {
        fields(teaching, "kind text topic_code generation_status model prompt_version fallback_code");
        oneOf(teaching, "kind", Set.of("explanation", "hint", "worked_example", "prerequisite_review", "practice", "diagnostic_question"));
        text(teaching, "text", 8, 4000);
        text(teaching, "model", 1, 128);
        same(request, teaching, "topic_code");
        oneOf(teaching, "generation_status", Set.of("generated", "fallback", "unavailable"));
        oneOf(teaching, "prompt_version", Set.of("day9-teaching-v1", "day10-teaching-v1", "day12-authored-v1"));
        oneOf(teaching, "fallback_code", Set.of("none", "provider_unavailable", "invalid_output", "unsupported_action",
                "missing_context", "active_exercise_context_missing", "hint_safety_rejected", "authored_safe_content", "generation_disabled"));
        check(teaching.path("generation_status").asText().equals("generated")
                == teaching.path("fallback_code").asText().equals("none"));
        if (teaching.path("model").asText().equals("authored-fractions-v1")
                || teaching.path("prompt_version").asText().equals("day12-authored-v1")) {
            equal(teaching, "model", "authored-fractions-v1");
            equal(teaching, "prompt_version", "day12-authored-v1");
            check(!teaching.path("generation_status").asText().equals("generated"));
        }
        if (teaching.path("fallback_code").asText().equals("authored_safe_content")) {
            equal(teaching, "model", "authored-fractions-v1");
            equal(teaching, "prompt_version", "day12-authored-v1");
            equal(teaching, "generation_status", "fallback");
        }
        if (teaching.path("kind").asText().equals("hint")
                && !teaching.path("generation_status").asText().equals("unavailable")
                && !request.path("active_exercise_id").isNull()
                && !request.path("active_exercise_id").isMissingNode()) {
            String hint = teaching.path("text").asText();
            boolean approved = false;
            for (JsonNode item : request.path("context").path("active_exercise").path("safe_hints")) {
                approved |= item.isTextual() && item.asText().equals(hint);
            }
            check(approved && hint.equals(hint.strip()) && hint.codePoints().noneMatch(character ->
                    Character.isDigit(character) || Character.getType(character) == Character.OTHER_NUMBER
                    || Character.getType(character) == Character.LETTER_NUMBER || character < 32));
            check(!java.util.regex.Pattern.compile(
                    "\\b(answer|solution|equals|equal to|result|therefore|finally|solve[ds]?)\\b|[=+*/^<>\\\\]",
                    java.util.regex.Pattern.CASE_INSENSITIVE).matcher(hint).find());
        }
    }

    private static void assessment(JsonNode request, JsonNode result) {
        JsonNode trusted = request.path("assessment_input");
        JsonNode assessment = result.path("assessment");
        fields(assessment, "contract_version request_id snapshot_version persistence evaluator_version detector_version public_result internal_evaluation event_proposals");
        envelope(request, assessment);
        equal(assessment, "evaluator_version", "restricted-sympy-v1");
        equal(assessment, "detector_version", "authored-match-v1");
        JsonNode publicResult = assessment.path("public_result");
        fields(publicResult, "result reason attempt_id assignment_id submission_id");
        for (String key : Set.of("attempt_id", "assignment_id", "submission_id")) same(trusted, publicResult, key);
        oneOf(publicResult, "result", RESULTS);
        oneOf(publicResult, "reason", REASONS);
        JsonNode evaluation = assessment.path("internal_evaluation");
        fields(evaluation, "result reason misconception_codes");
        same(publicResult, evaluation, "result");
        same(publicResult, evaluation, "reason");
        JsonNode codes = evaluation.path("misconception_codes");
        array(codes, 3);
        Set<String> allowedCodes = new HashSet<>();
        for (JsonNode pattern : trusted.path("rules").path("error_patterns")) allowedCodes.add(pattern.path("code").asText());
        Set<String> seenCodes = new HashSet<>();
        for (JsonNode code : codes) check(code.isTextual() && PATTERNS.contains(code.asText())
                && allowedCodes.contains(code.asText()) && seenCodes.add(code.asText()));
        String outcome = publicResult.path("result").asText();
        check(outcome.equals("incorrect") || codes.isEmpty());
        if (outcome.equals("correct")) equal(publicResult, "reason", "equivalent");
        if (outcome.equals("incorrect")) equal(publicResult, "reason", "not_equivalent");
        if (outcome.equals("ambiguous")) check(!Set.of("equivalent", "not_equivalent").contains(publicResult.path("reason").asText()));
        JsonNode mastery = result.path("mastery_proposal");
        fields(mastery, "contract_version request_id snapshot_version persistence policy_version calculation attempts_count_after last_attempt_at_after event_proposals");
        envelope(request, mastery);
        equal(mastery, "policy_version", "heuristic-v1");
        JsonNode calculation = mastery.path("calculation");
        fields(calculation, "new_score applied_delta raw_delta base_delta difficulty_weight hint_weight recency_weight");
        for (JsonNode field : calculation) decimal(field);
        BigDecimal score = decimal(calculation.path("new_score"));
        check(score.compareTo(BigDecimal.ZERO) >= 0 && score.compareTo(BigDecimal.ONE) <= 0
                && score.stripTrailingZeros().scale() <= 3);
        JsonNode previous = request.path("context").path("mastery");
        check(decimalOrZero(previous.path("score")).add(decimal(calculation.path("applied_delta")))
                .compareTo(score) == 0);
        int count = previous.path("attempts_count").asInt(0);
        check(mastery.path("attempts_count_after").isIntegralNumber()
                && mastery.path("attempts_count_after").asInt() == count + (outcome.equals("ambiguous") ? 0 : 1));
        if (outcome.equals("ambiguous")) {
            check(score.compareTo(decimalOrZero(previous.path("score"))) == 0);
            check(decimal(calculation.path("applied_delta")).signum() == 0);
            check(java.util.Objects.equals(instant(mastery.path("last_attempt_at_after")),
                    instant(previous.path("last_attempt_at"))));
        } else {
            Instant attempted = instant(request.path("answer_learning").path("attempted_at"));
            check(attempted != null);
            Instant last = instant(previous.path("last_attempt_at"));
            Instant expected = last != null && last.isAfter(attempted) ? last : attempted;
            check(expected.equals(instant(mastery.path("last_attempt_at_after"))));
        }
        JsonNode analysis = result.path("misconception_analysis");
        fields(analysis, "contract_version request_id snapshot_version persistence detector_version candidate_observations hypotheses event_proposals");
        envelope(request, analysis);
        equal(analysis, "detector_version", "authored-match-v1");
        array(analysis.path("candidate_observations"), 3);
        for (JsonNode observation : analysis.path("candidate_observations")) {
            fields(observation, "student_id session_id subject_code topic_id topic_code exercise_id attempt_id code detector_version result observed_at");
            scoped(request, observation);
            same(trusted, observation, "exercise_id");
            same(trusted, observation, "attempt_id");
            equal(observation, "detector_version", "authored-match-v1");
            equal(observation, "result", "incorrect");
            check(outcome.equals("incorrect") && seenCodes.contains(observation.path("code").asText()));
            check(java.util.Objects.equals(instant(request.path("answer_learning").path("attempted_at")),
                    instant(observation.path("observed_at"))));
        }
        array(analysis.path("hypotheses"), 3);
        for (JsonNode hypothesis : analysis.path("hypotheses")) {
            fields(hypothesis, "code detector_version confidence independent_exercises confirmed recommendation");
            oneOf(hypothesis, "code", PATTERNS);
            equal(hypothesis, "detector_version", "authored-match-v1");
            BigDecimal confidence = decimal(hypothesis.path("confidence"));
            check(confidence.signum() >= 0 && confidence.compareTo(new BigDecimal("0.900")) <= 0);
            check(hypothesis.path("independent_exercises").isIntegralNumber()
                    && hypothesis.path("independent_exercises").asInt() >= 1
                    && hypothesis.path("independent_exercises").asInt() <= 101);
            check(hypothesis.path("confirmed").isBoolean());
            check(hypothesis.path("recommendation").isNull()
                    || hypothesis.path("recommendation").asText().equals("worked_example"));
        }
        Set<JsonNode> expectedEvents = new HashSet<>();
        check(assessment.path("event_proposals").size() == 1
                && mastery.path("event_proposals").size() == 1
                && analysis.path("event_proposals").size() == analysis.path("candidate_observations").size());
        equal(assessment.path("event_proposals").path(0), "event_type", "attempt_evaluated");
        equal(mastery.path("event_proposals").path(0), "event_type", "mastery_updated");
        for (JsonNode event : analysis.path("event_proposals")) {
            equal(event, "event_type", "misconception_observed");
            boolean found = false;
            for (JsonNode observation : analysis.path("candidate_observations")) {
                found |= event.path("code").equals(observation.path("code"));
            }
            check(found);
        }
        for (JsonNode owner : new JsonNode[]{assessment, mastery, analysis}) {
            array(owner.path("event_proposals"), 5);
            for (JsonNode event : owner.path("event_proposals")) {
                event(request, event, publicResult, calculation);
                check(expectedEvents.add(event));
            }
        }
        array(result.path("event_proposals"), 5);
        Set<JsonNode> actualEvents = new HashSet<>();
        for (JsonNode event : result.path("event_proposals")) check(actualEvents.add(event));
        check(actualEvents.equals(expectedEvents));
    }

    private static void event(JsonNode request, JsonNode event, JsonNode publicResult, JsonNode calculation) {
        String type = event.path("event_type").asText();
        String keys = "event_type student_id session_id topic_id attempt_id idempotency_key ";
        switch (type) {
            case "attempt_evaluated" -> {
                fields(event, keys + "submission_id result evaluator_version");
                same(request.path("assessment_input"), event, "submission_id");
                same(publicResult, event, "result");
                equal(event, "evaluator_version", "restricted-sympy-v1");
            }
            case "mastery_updated" -> {
                fields(event, keys + "previous_score new_score policy_version");
                equal(event, "policy_version", "heuristic-v1");
                check(decimal(event.path("new_score")).compareTo(decimal(calculation.path("new_score"))) == 0);
                check(decimal(event.path("previous_score")).compareTo(decimalOrZero(request.path("context").path("mastery").path("score"))) == 0);
            }
            case "misconception_observed" -> {
                fields(event, keys + "exercise_id code detector_version visibility");
                same(request.path("assessment_input"), event, "exercise_id");
                oneOf(event, "code", PATTERNS);
                equal(event, "detector_version", "authored-match-v1");
                equal(event, "visibility", "internal");
            }
            default -> throw new IllegalArgumentException();
        }
        scoped(request, event);
        same(request.path("assessment_input"), event, "attempt_id");
        text(event, "idempotency_key", 1, 256);
        String expectedKey = type.equals("misconception_observed")
                ? type + ":" + request.path("student_id").asText() + ":" + event.path("code").asText()
                    + ":" + request.path("assessment_input").path("exercise_id").asText()
                : type + ":" + request.path("assessment_input").path("attempt_id").asText();
        equal(event, "idempotency_key", expectedKey);
    }

    private static void scoped(JsonNode request, JsonNode value) {
        for (String key : Set.of("student_id", "session_id")) same(request, value, key);
        same(request.path("context"), value, "topic_id");
        if (value.has("subject_code")) same(request, value, "subject_code");
        if (value.has("topic_code")) same(request, value, "topic_code");
    }
    private static void envelope(JsonNode request, JsonNode value) {
        equal(value, "contract_version", "1");
        equal(value, "persistence", "not_committed");
        same(request, value, "request_id");
        same(request, value, "snapshot_version");
    }
    private static BigDecimal decimalOrZero(JsonNode value) {
        return value.isMissingNode() || value.isNull() ? BigDecimal.ZERO : decimal(value);
    }
    private static Instant instant(JsonNode value) {
        if (value.isNull() || value.isMissingNode()) return null;
        check(value.isTextual());
        return Instant.parse(value.asText());
    }
    private static BigDecimal decimal(JsonNode value) {
        check(value.isNumber() || value.isTextual());
        BigDecimal result = new BigDecimal(value.asText());
        check(result.precision() <= 100 && Math.abs(result.scale()) <= 100);
        return result;
    }
    private static void same(JsonNode left, JsonNode right, String key) { same(left, right, key, key); }
    private static void same(JsonNode left, JsonNode right, String from, String to) {
        check(left.has(from) && right.has(to) && left.path(from).equals(right.path(to)));
    }
    private static void equal(JsonNode value, String key, String expected) {
        check(value.path(key).isTextual() && value.path(key).asText().equals(expected));
    }
    private static void oneOf(JsonNode value, String key, Set<String> options) {
        check(value.path(key).isTextual() && options.contains(value.path(key).asText()));
    }
    private static void text(JsonNode value, String key, int minimum, int maximum) {
        JsonNode field = value.path(key);
        check(field.isTextual() && field.asText().length() >= minimum && field.asText().length() <= maximum
                && !field.asText().isBlank());
    }
    private static void fields(JsonNode value, String keys) {
        check(value != null && value.isObject());
        Set<String> allowed = Set.of(keys.split(" "));
        value.fieldNames().forEachRemaining(key -> check(allowed.contains(key)));
        for (String key : allowed) check(value.has(key));
    }
    private static void array(JsonNode value, int maximum) { check(value.isArray() && value.size() <= maximum); }
    private static void check(boolean condition) { if (!condition) throw new IllegalArgumentException(); }
}
