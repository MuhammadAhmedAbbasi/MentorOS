package com.mentoros.backend.dashboard;

import com.mentoros.backend.catalog.CatalogService;
import com.mentoros.backend.common.ApiException;
import com.mentoros.backend.profile.ProfileService;
import java.sql.Timestamp;
import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DashboardService {
    private final JdbcTemplate jdbc;
    private final ProfileService profiles;
    private final CatalogService catalog;

    public DashboardService(JdbcTemplate jdbc, ProfileService profiles, CatalogService catalog) {
        this.jdbc = jdbc;
        this.profiles = profiles;
        this.catalog = catalog;
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public ProgressView progress(UUID studentId) {
        requireIdentity(studentId);
        return loadProgress(studentId);
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public DashboardView dashboard(UUID studentId) {
        requireIdentity(studentId);
        List<RecentSession> sessions = jdbc.query("SELECT s.id, s.topic_id, t.code AS topic_code, "
                        + "s.title, s.status, s.version, s.created_at, s.updated_at FROM teaching_session s "
                        + "JOIN topic t ON t.id = s.topic_id WHERE s.student_id = ? "
                        + "ORDER BY s.updated_at DESC, s.id DESC LIMIT 5",
                (row, index) -> new RecentSession(row.getObject("id", UUID.class),
                        row.getObject("topic_id", UUID.class), row.getString("topic_code"),
                        row.getString("title"), row.getString("status"), row.getLong("version"),
                        row.getTimestamp("created_at").toInstant(),
                        row.getTimestamp("updated_at").toInstant()), studentId);
        return new DashboardView(profiles.get(studentId), catalog.subjects(), sessions,
                loadProgress(studentId), null);
    }

    private ProgressView loadProgress(UUID studentId) {
        List<TopicProgress> topics = jdbc.query("SELECT m.topic_id, t.code, t.name, m.score, "
                        + "m.attempts_count, m.last_attempt_at FROM student_mastery m "
                        + "JOIN topic t ON t.id = m.topic_id WHERE m.student_id = ? ORDER BY t.code",
                (row, index) -> {
                    Timestamp lastAttempt = row.getTimestamp("last_attempt_at");
                    return new TopicProgress(row.getObject("topic_id", UUID.class),
                            row.getString("code"), row.getString("name"),
                            row.getBigDecimal("score").toPlainString(), row.getInt("attempts_count"),
                            lastAttempt == null ? null : lastAttempt.toInstant(), "heuristic-v1");
                }, studentId);
        int[] counts = jdbc.queryForObject("SELECT count(*) AS total, "
                        + "count(*) FILTER (WHERE result = 'correct') AS correct, "
                        + "count(*) FILTER (WHERE result = 'incorrect') AS incorrect, "
                        + "count(*) FILTER (WHERE result = 'ambiguous') AS ambiguous "
                        + "FROM assessment_attempt WHERE student_id = ?",
                (row, index) -> new int[]{row.getInt("total"), row.getInt("correct"),
                        row.getInt("incorrect"), row.getInt("ambiguous")}, studentId);
        if (counts == null) {
            throw new IllegalStateException("Assessment counts are unavailable");
        }
        return new ProgressView(topics, counts[0], counts[1], counts[2], counts[3]);
    }

    private static void requireIdentity(UUID studentId) {
        if (studentId == null) { throw new ApiException(401, "unauthorized"); }
    }
}
