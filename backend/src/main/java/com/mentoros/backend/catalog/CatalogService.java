package com.mentoros.backend.catalog;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.mentoros.backend.common.ApiException;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private static final String EXERCISE_QUERY = "SELECT e.*, t.code AS topic_code, "
            + "t.subject_id, s.code AS subject_code FROM exercise e "
            + "JOIN topic t ON t.id = e.topic_id JOIN subject s ON s.id = t.subject_id";
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    public CatalogService(JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    public List<SubjectView> subjects() {
        return jdbc.query("SELECT id, code, name FROM subject ORDER BY code",
                (row, index) -> new SubjectView(row.getObject("id", UUID.class),
                        row.getString("code"), row.getString("name")));
    }

    public List<TopicView> topics(UUID subjectId) {
        Boolean exists = jdbc.queryForObject("SELECT EXISTS (SELECT 1 FROM subject WHERE id = ?)",
                Boolean.class, subjectId);
        if (!Boolean.TRUE.equals(exists)) {
            throw new ApiException(404, "subject_not_found");
        }
        return jdbc.query("SELECT id, subject_id, code, name, teaching_supported "
                        + "FROM topic WHERE subject_id = ? ORDER BY code",
                (row, index) -> new TopicView(row.getObject("id", UUID.class),
                        row.getObject("subject_id", UUID.class), row.getString("code"),
                        row.getString("name"), row.getBoolean("teaching_supported")), subjectId);
    }

    public Topic topic(UUID topicId) {
        return jdbc.query("SELECT t.*, s.code AS subject_code FROM topic t "
                        + "JOIN subject s ON s.id = t.subject_id WHERE t.id = ?",
                (row, index) -> new Topic(row.getObject("id", UUID.class),
                        row.getObject("subject_id", UUID.class), row.getString("subject_code"),
                        row.getString("code"), row.getString("name"),
                        row.getBoolean("teaching_supported")), topicId)
                .stream().findFirst().orElseThrow(() -> new ApiException(404, "topic_not_found"));
    }

    public List<AssessmentView> assessments(UUID topicId) {
        if (topicId != null) {
            topic(topicId);
        }
        String sql = EXERCISE_QUERY + (topicId == null ? "" : " WHERE e.topic_id = ?")
                + " ORDER BY t.code, e.difficulty, e.id";
        List<Exercise> exercises = topicId == null
                ? jdbc.query(sql, this::mapExercise) : jdbc.query(sql, this::mapExercise, topicId);
        return exercises.stream().map(this::publicAssessment).toList();
    }

    public AssessmentView assessment(UUID exerciseId) {
        return publicAssessment(exercise(exerciseId));
    }

    /** Internal use only: never return this private record from an API route. */
    public Exercise exercise(UUID exerciseId) {
        return jdbc.query(EXERCISE_QUERY + " WHERE e.id = ?", this::mapExercise, exerciseId)
                .stream().findFirst().orElseThrow(() -> new ApiException(404, "assessment_not_found"));
    }

    private AssessmentView publicAssessment(Exercise exercise) {
        return new AssessmentView(exercise.id(), exercise.topicId(), exercise.topicCode(),
                exercise.question(), exercise.difficulty(), !exercise.safeHints().isEmpty());
    }

    private Exercise mapExercise(ResultSet row, int index) throws SQLException {
        try {
            JsonNode patterns = json.readTree(row.getString("error_patterns"));
            List<String> hints = json.readValue(row.getString("safe_hints"), new TypeReference<>() {});
            return new Exercise(row.getObject("id", UUID.class), row.getObject("topic_id", UUID.class),
                    row.getString("topic_code"), row.getObject("subject_id", UUID.class),
                    row.getString("subject_code"), row.getString("question"),
                    row.getString("reference_expression"), row.getInt("difficulty"), patterns, hints);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Stored curriculum data is invalid");
        }
    }

    public record Topic(UUID id, UUID subjectId, String subjectCode, String code, String name,
                        boolean teachingSupported) {}

    public record Exercise(UUID id, UUID topicId, String topicCode, UUID subjectId,
                           String subjectCode, String question, String referenceExpression,
                           int difficulty, JsonNode errorPatterns, List<String> safeHints) {
        public Exercise {
            errorPatterns = errorPatterns.deepCopy();
            safeHints = List.copyOf(safeHints);
        }
    }
}
