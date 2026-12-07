package com.mentoros.backend.profile;

import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import jakarta.validation.Valid;
import java.util.UUID;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/students/me")
@SecurityRequirement(name = "studentBearer")
public class ProfileController {
    private final ProfileService profiles;

    public ProfileController(ProfileService profiles) {
        this.profiles = profiles;
    }

    @GetMapping
    public ProfileView get(@AuthenticationPrincipal UUID userId) {
        return profiles.get(userId);
    }

    @PatchMapping
    public ProfileView patch(@AuthenticationPrincipal UUID userId,
            @Valid @RequestBody ProfilePatch patch) {
        return profiles.patch(userId, patch);
    }
}
