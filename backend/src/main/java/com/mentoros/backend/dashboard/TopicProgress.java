package com.mentoros.backend.dashboard;

import io.swagger.v3.oas.annotations.media.Schema;
import java.time.Instant;
import java.util.UUID;

/** A deterministic evidence-based heuristic score, not certified educational mastery. */
public record TopicProgress(UUID topicId, String topicCode, String topicName,
                            @Schema(description = "Decimal heuristic-v1 score; not a calibrated probability")
                            String score, int assessedAttempts,
                            @Schema(nullable = true) Instant lastAttemptAt, String policyVersion) {}
