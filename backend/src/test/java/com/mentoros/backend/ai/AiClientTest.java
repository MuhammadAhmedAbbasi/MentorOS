package com.mentoros.backend.ai;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.mentoros.backend.common.ApiException;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AiClientTest {
    private final ObjectMapper mapper = new ObjectMapper();
    private final AtomicReference<byte[]> response = new AtomicReference<>();
    private final AtomicReference<String> seenAuthorization = new AtomicReference<>();
    private final AtomicReference<JsonNode> seenRequest = new AtomicReference<>();
    private final AtomicReference<String> contentType = new AtomicReference<>("application/json");
    private volatile int status = 200;
    private volatile boolean stall;
    private HttpServer server;
    private ExecutorService executor;
    private AiClient client;
    private ObjectNode request;
    private ObjectNode valid;

    @BeforeEach
    void setup() throws Exception {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        executor = Executors.newCachedThreadPool();
        server.setExecutor(executor);
        server.createContext("/internal/v1/tutoring/adapt", exchange -> {
            seenAuthorization.set(exchange.getRequestHeaders().getFirst("Authorization"));
            seenRequest.set(mapper.readTree(exchange.getRequestBody()));
            byte[] bytes = response.get();
            exchange.getResponseHeaders().set("Content-Type", contentType.get());
            exchange.sendResponseHeaders(status, bytes.length);
            try (var output = exchange.getResponseBody()) {
                if (stall) {
                    output.write(bytes, 0, 1);
                    output.flush();
                    try { Thread.sleep(2500); }
                    catch (InterruptedException interrupted) { Thread.currentThread().interrupt(); }
                    return;
                }
                output.write(bytes);
            } catch (java.io.IOException ignored) {
                // Timeout/oversize tests deliberately cancel this owned HTTP exchange.
            } finally { exchange.close(); }
        });
        server.start();
        client = new AiClient(mapper, origin(), "synthetic-service-token-of-at-least-32-characters", 1);
        request = mapper.createObjectNode();
        request.put("student_id", UUID.randomUUID().toString());
        request.put("session_id", UUID.randomUUID().toString());
        request.put("subject_code", "math");
        request.put("topic_code", "fractions");
        request.put("contract_version", "1");
        request.put("request_id", UUID.randomUUID().toString());
        request.put("snapshot_version", "1");
        request.put("intent", "question");
        request.put("student_message", "Help with fractions");
        valid = request.deepCopy();
        valid.remove(java.util.List.of("intent", "student_message"));
        valid.put("persistence", "not_committed");
        valid.put("route", "conversation");
        valid.put("diagnostic_signal", "unknown");
        valid.putObject("decision").put("action", "explain").put("reason", "developing_understanding").put("status", "decision_only");
        valid.putNull("assessment");
        valid.putArray("event_proposals");
        valid.putNull("mastery_proposal");
        valid.putNull("misconception_analysis");
        valid.putObject("teaching_response").put("kind", "explanation").put("text", "Fractions name equal-sized parts.")
                .put("topic_code", "fractions").put("generation_status", "fallback").put("model", "authored-fractions-v1")
                .put("prompt_version", "day12-authored-v1").put("fallback_code", "authored_safe_content");
        valid.putObject("next_action").put("action", "explain").put("reason", "continue_selected_action")
                .put("topic_code", "fractions").put("basis", "authorized_snapshot")
                .put("assignment_status", "recommendation_only").put("planner_version", "adaptive-rules-v1");
        respond(valid);
    }

    @AfterEach void cleanup() {
        client.close();
        server.stop(0);
        executor.shutdownNow();
    }

    @Test void authenticatedAuthoredResultPassesWithoutChangingEvidence() {
        assertEquals(valid, client.adapt(request));
        assertTrue(seenAuthorization.get().startsWith("Bearer synthetic-service-token"));
        assertEquals(request, seenRequest.get());
    }

    @Test void crossStudentAndStaleVersionResponsesAreRejected() throws Exception {
        valid.put("student_id", UUID.randomUUID().toString());
        respond(valid);
        assertError(502, "ai_invalid_response");
        valid.set("student_id", request.path("student_id"));
        valid.put("snapshot_version", "old");
        respond(valid);
        assertError(502, "ai_invalid_response");
    }

    @Test void referenceAndUnknownFieldsCannotBeReturned() throws Exception {
        valid.put("reference_expression", "SYNTHETIC-PRIVATE-REFERENCE");
        respond(valid);
        ApiException error = assertError(502, "ai_invalid_response");
        assertFalse(error.getMessage().contains("REFERENCE"));
    }

    @Test void wrongTeachingMetadataAndGeneratedFallbackMixturesAreRejected() throws Exception {
        ((ObjectNode) valid.path("teaching_response")).put("model", "unapproved-other-source");
        respond(valid);
        assertError(502, "ai_invalid_response");
        ((ObjectNode) valid.path("teaching_response")).put("model", "authored-fractions-v1")
                .put("generation_status", "generated");
        respond(valid);
        assertError(502, "ai_invalid_response");
    }

    @Test void conversationCannotProposeMasteryOrAssessment() throws Exception {
        valid.putObject("mastery_proposal").put("new_score", "1.0");
        respond(valid);
        assertError(502, "ai_invalid_response");
    }

    @Test void invalidJsonAndNonJsonContentTypeAreRejected() {
        response.set("not-json-private-provider-detail".getBytes(StandardCharsets.UTF_8));
        assertError(502, "ai_invalid_response");
        contentType.set("text/html");
        assertError(502, "ai_invalid_response");
    }

    @Test void unavailableAndRedirectStatusesAreNeverTrusted() {
        status = 503;
        assertError(503, "ai_unavailable");
        status = 302;
        assertError(503, "ai_unavailable");
    }

    @Test void oversizedBodyIsRejectedBeforeUnboundedAllocation() {
        response.set(new byte[262_145]);
        assertError(502, "ai_invalid_response");
    }

    @Test void deadlineIncludesStalledResponseBody() {
        stall = true;
        assertTimeoutPreemptively(Duration.ofSeconds(3), () -> assertError(504, "ai_timeout"));
    }

    @Test void missingCredentialFailsClosedWithoutMakingRequest() {
        try (AiClient unconfigured = new AiClient(mapper, origin(), "", 1)) {
            ApiException error = assertThrows(ApiException.class, () -> unconfigured.adapt(request));
            assertEquals("ai_not_configured", error.code());
            assertNull(seenRequest.get());
        }
    }

    @Test void completeScopedAssessmentAndAuditProposalsPass() throws Exception {
        prepareAnswer();
        assertEquals(valid, client.adapt(request));
    }

    @Test void assessmentCannotChangeAttemptScopeOrForgeMasteryBounds() throws Exception {
        prepareAnswer();
        ((ObjectNode) valid.at("/assessment/public_result")).put("attempt_id", UUID.randomUUID().toString());
        respond(valid);
        assertError(502, "ai_invalid_response");
        prepareAnswer();
        ((ObjectNode) valid.at("/mastery_proposal/calculation")).put("new_score", "1.001");
        respond(valid);
        assertError(502, "ai_invalid_response");
    }

    @Test void assessmentRequiresAuditsAndMatchingPublicInternalResult() throws Exception {
        prepareAnswer();
        ((ObjectNode) valid.path("assessment")).putArray("event_proposals");
        respond(valid);
        assertError(502, "ai_invalid_response");
        prepareAnswer();
        ((ObjectNode) valid.at("/assessment/internal_evaluation")).put("result", "incorrect");
        respond(valid);
        assertError(502, "ai_invalid_response");
    }

    @Test void timestampsCompareAsInstantsAndRecencyNeverMovesBackwards() throws Exception {
        prepareAnswer();
        ((ObjectNode) request.path("answer_learning")).put("attempted_at", "2026-12-07T08:00:00.123Z");
        ((ObjectNode) valid.path("mastery_proposal")).put("last_attempt_at_after", "2026-12-07T08:00:00.123000Z");
        respond(valid);
        assertEquals(valid, client.adapt(request));
        ((ObjectNode) request.at("/context/mastery")).put("attempts_count", 1)
                .put("last_attempt_at", "2026-12-07T08:00:01Z");
        ((ObjectNode) valid.path("mastery_proposal")).put("attempts_count_after", 2)
                .put("last_attempt_at_after", "2026-12-07T08:00:01.000000Z");
        respond(valid);
        assertEquals(valid, client.adapt(request));
    }

    @Test void ambiguousAssessmentPreservesSemanticPreviousTimestamp() throws Exception {
        prepareAnswer();
        ((ObjectNode) request.at("/context/mastery")).put("attempts_count", 1)
                .put("last_attempt_at", "2026-12-07T07:59:00.123Z");
        ((ObjectNode) valid.at("/assessment/public_result")).put("result", "ambiguous").put("reason", "unsupported_input");
        ((ObjectNode) valid.at("/assessment/internal_evaluation")).put("result", "ambiguous").put("reason", "unsupported_input");
        ((ObjectNode) valid.at("/assessment/event_proposals/0")).put("result", "ambiguous");
        ((ObjectNode) valid.path("mastery_proposal")).put("attempts_count_after", 1)
                .put("last_attempt_at_after", "2026-12-07T07:59:00.123000Z");
        ((ObjectNode) valid.at("/mastery_proposal/calculation")).put("new_score", "0.000").put("applied_delta", "0.000");
        ((ObjectNode) valid.at("/mastery_proposal/event_proposals/0")).put("new_score", "0.000");
        respond(valid);
        assertEquals(valid, client.adapt(request));
    }

    @Test void eventKeysCannotPoisonIdempotencyLedger() throws Exception {
        prepareAnswer();
        ((ObjectNode) valid.at("/assessment/event_proposals/0")).put("idempotency_key", "attempt_evaluated:foreign");
        respond(valid);
        assertError(502, "ai_invalid_response");
    }

    @Test void scoreDeltaMustAgreeWithBeforeAndAfterValues() throws Exception {
        prepareAnswer();
        ((ObjectNode) valid.at("/mastery_proposal/calculation")).put("applied_delta", "0.900");
        respond(valid);
        assertError(502, "ai_invalid_response");
    }

    @Test void activeHintMustBeExactApprovedSolutionFreeText() throws Exception {
        request.put("active_exercise_id", UUID.randomUUID().toString());
        request.putObject("context").putObject("active_exercise").putArray("safe_hints")
                .add("Find a common denominator before combining the fractions.");
        ObjectNode teaching = (ObjectNode) valid.path("teaching_response");
        teaching.put("kind", "hint").put("text", "Find a common denominator before combining the fractions.");
        respond(valid);
        assertEquals(valid, client.adapt(request));
        teaching.put("text", "The answer is 5/6.");
        respond(valid);
        assertError(502, "ai_invalid_response");
        teaching.put("text", "Just multiply the denominators.");
        respond(valid);
        assertError(502, "ai_invalid_response");
    }

    private void prepareAnswer() throws Exception {
        request.put("intent", "answer");
        ObjectNode input = request.putObject("assessment_input");
        for (String key : java.util.List.of("attempt_id", "assignment_id", "submission_id", "exercise_id")) {
            input.put(key, UUID.randomUUID().toString());
        }
        input.putObject("rules").putArray("error_patterns");
        ObjectNode context = request.putObject("context");
        context.put("topic_id", UUID.randomUUID().toString());
        context.putObject("mastery").put("score", 0).put("attempts_count", 0).putNull("last_attempt_at");
        request.putObject("answer_learning").put("attempted_at", "2026-12-07T08:00:00Z").put("hints_used", 0);
        valid.put("route", "answer");
        valid.putNull("diagnostic_signal");
        valid.putNull("teaching_response");
        valid.putObject("decision").put("action", "fallback").put("reason", "answer_evaluated").put("status", "evaluated");
        ObjectNode assessment = envelope();
        assessment.put("evaluator_version", "restricted-sympy-v1").put("detector_version", "authored-match-v1");
        ObjectNode publicResult = assessment.putObject("public_result").put("result", "correct").put("reason", "equivalent");
        for (String key : java.util.List.of("attempt_id", "assignment_id", "submission_id")) publicResult.set(key, input.path(key));
        assessment.putObject("internal_evaluation").put("result", "correct").put("reason", "equivalent").putArray("misconception_codes");
        ObjectNode attemptEvent = event("attempt_evaluated");
        attemptEvent.set("submission_id", input.path("submission_id"));
        attemptEvent.put("result", "correct").put("evaluator_version", "restricted-sympy-v1");
        assessment.putArray("event_proposals").add(attemptEvent);
        valid.set("assessment", assessment);
        ObjectNode mastery = envelope().put("policy_version", "heuristic-v1").put("attempts_count_after", 1)
                .put("last_attempt_at_after", "2026-12-07T08:00:00Z");
        ObjectNode calculation = mastery.putObject("calculation");
        for (String key : java.util.List.of("new_score", "applied_delta", "raw_delta", "base_delta",
                "difficulty_weight", "hint_weight", "recency_weight")) calculation.put(key, "0.060");
        ObjectNode masteryEvent = event("mastery_updated").put("previous_score", "0.000")
                .put("new_score", "0.060").put("policy_version", "heuristic-v1");
        mastery.putArray("event_proposals").add(masteryEvent);
        valid.set("mastery_proposal", mastery);
        ObjectNode analysis = envelope().put("detector_version", "authored-match-v1");
        analysis.putArray("candidate_observations");
        analysis.putArray("hypotheses");
        analysis.putArray("event_proposals");
        valid.set("misconception_analysis", analysis);
        valid.putArray("event_proposals").add(attemptEvent).add(masteryEvent);
        ((ObjectNode) valid.path("next_action")).put("action", "practice").put("reason", "correct_needs_independent_practice")
                .put("basis", "proposed_learning");
        respond(valid);
    }

    private ObjectNode envelope() {
        ObjectNode value = mapper.createObjectNode().put("contract_version", "1").put("persistence", "not_committed");
        value.set("request_id", request.path("request_id"));
        value.set("snapshot_version", request.path("snapshot_version"));
        return value;
    }

    private ObjectNode event(String type) {
        ObjectNode value = mapper.createObjectNode().put("event_type", type)
                .put("idempotency_key", type + ":" + request.at("/assessment_input/attempt_id").asText());
        value.set("student_id", request.path("student_id"));
        value.set("session_id", request.path("session_id"));
        value.set("topic_id", request.at("/context/topic_id"));
        value.set("attempt_id", request.at("/assessment_input/attempt_id"));
        return value;
    }

    private String origin() { return "http://127.0.0.1:" + server.getAddress().getPort(); }
    private void respond(JsonNode value) throws Exception { response.set(mapper.writeValueAsBytes(value)); }
    private ApiException assertError(int statusCode, String code) {
        ApiException error = assertThrows(ApiException.class, () -> client.adapt(request));
        assertEquals(statusCode, error.status());
        assertEquals(code, error.code());
        return error;
    }
}
