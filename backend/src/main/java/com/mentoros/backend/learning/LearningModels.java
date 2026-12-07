package com.mentoros.backend.learning;

import jakarta.validation.constraints.*;
import io.swagger.v3.oas.annotations.media.Schema;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public final class LearningModels {
    private LearningModels() {}
    public record CreateSession(@NotNull UUID topicId, @Schema(nullable=true) @Size(max=120) String title) {}
    public record Assign(@NotNull UUID exerciseId, @NotNull @PositiveOrZero Long expectedVersion) {}
    public record Close(@NotNull @PositiveOrZero Long expectedVersion) {}
    public enum RequestedAction { explain, hint, worked_example, review_prerequisite, practice, diagnose }
    public record SendMessage(@NotNull UUID submissionId, @NotNull @PositiveOrZero Long expectedVersion,
            @NotBlank @Size(max=4000) String message, @Schema(nullable=true) RequestedAction requestedAction) {}
    public record Answer(@NotNull UUID sessionId, @NotNull UUID assignmentId, @NotNull UUID submissionId,
            @NotNull @PositiveOrZero Long expectedVersion, @NotBlank @Size(max=256) String answer) {}
    public record SessionView(UUID id, long cursor, UUID topicId, String topicCode, String title,
            String status, long version, Instant createdAt, Instant updatedAt,
            @Schema(nullable=true) AssignmentView activeAssignment) {}
    public record AssignmentView(UUID id, UUID exerciseId, String question, int difficulty,
            boolean hintsAvailable, int hintsUsed) {}
    public record Page<T>(List<T> items, @Schema(nullable=true) Long nextCursor) {}
    public record TeachingView(String kind, String generationStatus, String model,
            String promptVersion, String fallbackCode) {}
    public record MessageView(UUID id, long sequence, String role, String content,
            @Schema(nullable=true) TeachingView teaching, Instant createdAt) {}
    public record AssessmentResult(UUID attemptId, UUID assignmentId, UUID submissionId,
            String result, String reason, String evaluatorVersion) {}
    public record MasteryView(String score, int assessedAttempts, String policyVersion) {}
    public record NextActionView(String action, String reason, String basis, String assignmentStatus) {}
    public record TurnResult(UUID submissionId, UUID sessionId, long version,
            List<MessageView> messages, @Schema(nullable=true) AssessmentResult assessment,
            @Schema(nullable=true) MasteryView progress,
            NextActionView nextAction, String persistence) {}
}
