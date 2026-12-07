package com.mentoros.backend.dashboard;

import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@SecurityRequirement(name = "studentBearer")
public class DashboardController {
    private final DashboardService dashboard;

    public DashboardController(DashboardService dashboard) { this.dashboard = dashboard; }

    @GetMapping("/api/v1/progress/me")
    public ProgressView progress(@AuthenticationPrincipal UUID studentId) {
        return dashboard.progress(studentId);
    }

    @GetMapping("/api/v1/dashboard/me")
    public DashboardView dashboard(@AuthenticationPrincipal UUID studentId) {
        return dashboard.dashboard(studentId);
    }
}
