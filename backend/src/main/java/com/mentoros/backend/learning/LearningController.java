package com.mentoros.backend.learning;

import static com.mentoros.backend.learning.LearningModels.*;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;

@RestController @Validated @SecurityRequirement(name="studentBearer")
public class LearningController {
    private final LearningService learning;
    public LearningController(LearningService learning) { this.learning = learning; }
    @PostMapping("/api/v1/teaching/sessions") @ResponseStatus(HttpStatus.CREATED)
    public SessionView create(@AuthenticationPrincipal UUID student, @Valid @RequestBody CreateSession request) {
        return learning.create(student, request);
    }
    @GetMapping("/api/v1/teaching/sessions")
    public Page<SessionView> sessions(@AuthenticationPrincipal UUID student,
            @RequestParam(defaultValue="0") @PositiveOrZero long after,
            @RequestParam(defaultValue="20") @Min(1) @Max(50) int limit) {
        return learning.sessions(student, after, limit);
    }
    @GetMapping("/api/v1/teaching/sessions/{id}")
    public SessionView session(@AuthenticationPrincipal UUID student, @PathVariable UUID id) {
        return learning.session(student, id);
    }
    @PostMapping("/api/v1/teaching/sessions/{id}/assignments") @ResponseStatus(HttpStatus.CREATED)
    public SessionView assign(@AuthenticationPrincipal UUID student, @PathVariable UUID id,
            @Valid @RequestBody Assign request) { return learning.assign(student, id, request); }
    @PostMapping("/api/v1/teaching/sessions/{id}/close")
    public SessionView close(@AuthenticationPrincipal UUID student, @PathVariable UUID id,
            @Valid @RequestBody Close request) { return learning.close(student, id, request); }
    @GetMapping("/api/v1/teaching/sessions/{id}/messages")
    public Page<MessageView> messages(@AuthenticationPrincipal UUID student, @PathVariable UUID id,
            @RequestParam(defaultValue="0") @PositiveOrZero long after,
            @RequestParam(defaultValue="20") @Min(1) @Max(50) int limit) {
        return learning.messages(student, id, after, limit);
    }
    @PostMapping("/api/v1/teaching/sessions/{id}/messages")
    public TurnResult message(@AuthenticationPrincipal UUID student, @PathVariable UUID id,
            @Valid @RequestBody SendMessage request) { return learning.message(student, id, request); }
    @PostMapping("/api/v1/assessments/{exerciseId}/attempts")
    public TurnResult answer(@AuthenticationPrincipal UUID student, @PathVariable UUID exerciseId,
            @Valid @RequestBody Answer request) { return learning.answer(student, exerciseId, request); }
}
