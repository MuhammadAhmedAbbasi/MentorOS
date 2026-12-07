package com.mentoros.backend.dashboard;

import com.mentoros.backend.catalog.SubjectView;
import com.mentoros.backend.profile.ProfileView;
import io.swagger.v3.oas.annotations.media.Schema;
import java.util.List;

public record DashboardView(ProfileView profile, List<SubjectView> subjects,
                            List<RecentSession> recentSessions, ProgressView progress,
                            @Schema(nullable = true, description = "No dashboard recommendation policy is implemented")
                            String recommendation) {
    public DashboardView {
        subjects = List.copyOf(subjects);
        recentSessions = List.copyOf(recentSessions);
    }
}
