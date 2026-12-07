package com.mentoros.backend.health;

import com.mentoros.backend.common.ApiException;
import java.util.Map;
import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class HealthController {
    private final JdbcTemplate jdbc;
    public HealthController(JdbcTemplate jdbc) { this.jdbc = jdbc; }

    @GetMapping("/health")
    public Map<String, String> health() { return Map.of("status", "ok", "service", "mentoros-backend"); }

    @GetMapping("/ready")
    public Map<String, String> ready() {
        try {
            jdbc.queryForObject("SELECT 1", Integer.class);
            return Map.of("status", "ready");
        } catch (DataAccessException exception) {
            throw new ApiException(503, "database_unavailable");
        }
    }
}
