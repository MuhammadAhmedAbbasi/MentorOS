package com.mentoros.backend;

import static org.junit.jupiter.api.Assertions.*;
import java.util.UUID;
import java.util.List;
import javax.sql.DataSource;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

/** Upgrade a separate fictional Day13 schema without resetting existing identity data. */
@SpringBootTest @ActiveProfiles("test")
class MigrationUpgradeTest {
    @Autowired DataSource dataSource;

    @Test void day13AccountsSurviveDay14AdditiveMigration() {
        String schema="day14_upgrade_"+UUID.randomUUID().toString().replace("-","");
        JdbcTemplate jdbc=new JdbcTemplate(dataSource);
        try {
            Flyway.configure().dataSource(dataSource).schemas(schema).defaultSchema(schema)
                    .target("1").load().migrate();
            UUID student=UUID.randomUUID();
            jdbc.update("INSERT INTO "+schema+".app_user(id,email,password_hash) VALUES (?,?,?)",
                    student,"upgrade@example.test","synthetic-migration-hash-placeholder");
            jdbc.update("INSERT INTO "+schema+".student_profile(user_id,learning_goals) VALUES (?,?)",
                    student,"Preserve fictional profile during upgrade");
            Flyway.configure().dataSource(dataSource).schemas(schema).defaultSchema(schema).load().migrate();
            assertEquals("Preserve fictional profile during upgrade",jdbc.queryForObject(
                    "SELECT learning_goals FROM "+schema+".student_profile WHERE user_id=?",String.class,student));
            assertEquals(6,jdbc.queryForObject("SELECT count(*) FROM "+schema+".exercise",Integer.class));
            // Flyway also records schema creation; assert the exact successful SQL versions.
            assertEquals(List.of("1","2"),jdbc.queryForList("SELECT version FROM "+schema
                    + ".flyway_schema_history WHERE success AND type='SQL' ORDER BY installed_rank",String.class));
        } finally {
            // Only the generated, validated alphanumeric schema belongs to this test.
            jdbc.execute("DROP SCHEMA IF EXISTS "+schema+" CASCADE");
        }
    }
}
