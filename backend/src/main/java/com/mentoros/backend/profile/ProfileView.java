package com.mentoros.backend.profile;

import io.swagger.v3.oas.annotations.media.Schema;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

public record ProfileView(UUID userId, String email, @Schema(nullable = true) String educationalLevel,
        String learningGoals, List<String> subjectsOfInterest, String learningPreferences,
        boolean onboardingComplete, Instant updatedAt) {
    public ProfileView {
        subjectsOfInterest = List.copyOf(subjectsOfInterest);
    }
}
