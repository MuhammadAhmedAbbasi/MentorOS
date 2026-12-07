package com.mentoros.backend.profile;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.mentoros.backend.common.ApiException;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProfileService {
    private static final String SELECT_PROFILE = "SELECT p.*, u.email FROM student_profile p "
            + "JOIN app_user u ON u.id = p.user_id WHERE p.user_id = ?";
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    public ProfileService(JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    public ProfileView get(UUID userId) {
        return load(userId, false);
    }

    @Transactional
    public ProfileView patch(UUID userId, ProfilePatch patch) {
        ProfileView current = load(userId, true);
        String level = patch.hasEducationalLevel()
                ? patch.getEducationalLevel() : current.educationalLevel();
        String goals = patch.getLearningGoals() == null
                ? current.learningGoals() : patch.getLearningGoals();
        List<String> subjects = patch.getSubjectsOfInterest() == null
                ? current.subjectsOfInterest() : patch.getSubjectsOfInterest();
        String preferences = patch.getLearningPreferences() == null
                ? current.learningPreferences() : patch.getLearningPreferences();
        boolean complete = patch.getOnboardingComplete() == null
                ? current.onboardingComplete() : patch.getOnboardingComplete();
        jdbc.update("UPDATE student_profile SET educational_level = ?, learning_goals = ?, "
                        + "subjects_of_interest = CAST(? AS jsonb), learning_preferences = ?, "
                        + "onboarding_complete = ?, updated_at = ? WHERE user_id = ?",
                level, goals, serializeSubjects(subjects), preferences, complete,
                Timestamp.from(Instant.now()), userId);
        return load(userId, false);
    }

    private ProfileView load(UUID userId, boolean lock) {
        if (userId == null) {
            throw new ApiException(401, "unauthorized");
        }
        return jdbc.query(SELECT_PROFILE + (lock ? " FOR UPDATE OF p" : ""), this::map, userId)
                .stream().findFirst().orElseThrow(() -> new ApiException(404, "profile_not_found"));
    }

    private ProfileView map(ResultSet row, int index) throws SQLException {
        try {
            List<String> subjects = json.readValue(row.getString("subjects_of_interest"),
                    new TypeReference<List<String>>() {});
            return new ProfileView(row.getObject("user_id", UUID.class), row.getString("email"),
                    row.getString("educational_level"), row.getString("learning_goals"), subjects,
                    row.getString("learning_preferences"), row.getBoolean("onboarding_complete"),
                    row.getTimestamp("updated_at").toInstant());
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Stored profile data is invalid");
        }
    }

    private String serializeSubjects(List<String> subjects) {
        try {
            return json.writeValueAsString(subjects);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException("Profile serialization failed");
        }
    }
}
