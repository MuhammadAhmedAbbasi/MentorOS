package com.mentoros.backend.catalog;

import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import java.util.List;
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@SecurityRequirement(name = "studentBearer")
public class CatalogController {
    private final CatalogService catalog;

    public CatalogController(CatalogService catalog) { this.catalog = catalog; }

    @GetMapping("/api/v1/subjects")
    public List<SubjectView> subjects() { return catalog.subjects(); }

    @GetMapping("/api/v1/subjects/{subjectId}/topics")
    public List<TopicView> topics(@PathVariable UUID subjectId) { return catalog.topics(subjectId); }

    @GetMapping("/api/v1/assessments")
    public List<AssessmentView> assessments(@RequestParam(required = false) UUID topicId) {
        return catalog.assessments(topicId);
    }

    @GetMapping("/api/v1/assessments/{assessmentId}")
    public AssessmentView assessment(@PathVariable UUID assessmentId) {
        return catalog.assessment(assessmentId);
    }
}
