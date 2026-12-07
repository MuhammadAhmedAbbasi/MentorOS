package com.mentoros.backend.catalog;

import java.util.UUID;

/** Student-safe exercise projection: reference expressions and detector rules stay private. */
public record AssessmentView(UUID id, UUID topicId, String topicCode, String question,
                             int difficulty, boolean hintsAvailable) {}
