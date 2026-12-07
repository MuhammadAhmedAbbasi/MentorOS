package com.mentoros.backend;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.HexFormat;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.*;

/** Exercises the running HTTP/security/transaction boundary against real PostgreSQL. */
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@ActiveProfiles("test")
class BackendIntegrationTest {
    private static final String PASSWORD = "SyntheticPassword!42";

    @LocalServerPort
    private int port;

    @Autowired
    private ObjectMapper mapper;

    @Autowired
    private JdbcTemplate jdbc;

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    @Test
    void migrationsHealthAndReadinessUseRealDatabase() throws Exception {
        assertEquals(200, call("GET", "/health", null, null).statusCode());
        assertEquals(200, call("GET", "/ready", null, null).statusCode());
        assertTrue(jdbc.queryForObject(
                "select count(*) from flyway_schema_history where success", Integer.class) > 0);
        assertEquals("PostgreSQL", jdbc.execute((java.sql.Connection connection) ->
                connection.getMetaData().getDatabaseProductName()));
    }

    @Test
    void registrationAtomicallyCreatesPrivateAccountProfileAndHashedSession() throws Exception {
        String email = email().toUpperCase(java.util.Locale.ROOT);
        HttpResponse<String> response = call("POST", "/api/v1/auth/register", null,
                Map.of("email", email, "password", PASSWORD));
        assertEquals(201, response.statusCode(), response.body());
        JsonNode body = json(response);
        String id = body.at("/user/id").asText();
        UUID.fromString(id);
        String token = body.path("accessToken").asText();
        assertTrue(token.length() >= 40);
        assertEquals("Bearer", body.path("tokenType").asText());
        assertEquals(86400, body.path("expiresIn").asLong());
        assertEquals(email.toLowerCase(java.util.Locale.ROOT), body.at("/user/email").asText());
        assertFalse(body.at("/user/createdAt").asText().isBlank());
        assertFalse(response.body().contains("password"));
        assertFalse(response.body().contains("token_hash"));

        String passwordHash = jdbc.queryForObject(
                "select password_hash from app_user where id = ?", String.class, UUID.fromString(id));
        assertNotEquals(PASSWORD, passwordHash);
        assertTrue(new BCryptPasswordEncoder().matches(PASSWORD, passwordHash));
        String tokenHash = jdbc.queryForObject(
                "select token_hash from auth_session where user_id = ?", String.class,
                UUID.fromString(id));
        assertNotEquals(token, tokenHash);
        assertEquals(sha256(token), tokenHash);
        assertEquals(1, jdbc.queryForObject(
                "select count(*) from student_profile where user_id = ?", Integer.class,
                UUID.fromString(id)));

        JsonNode profile = json(call("GET", "/api/v1/students/me", token, null));
        assertEquals(id, profile.path("userId").asText());
        assertTrue(profile.path("educationalLevel").isNull());
        assertEquals("", profile.path("learningGoals").asText());
        assertTrue(profile.path("subjectsOfInterest").isArray());
        assertEquals(0, profile.path("subjectsOfInterest").size());
        assertEquals("", profile.path("learningPreferences").asText());
        assertFalse(profile.path("onboardingComplete").asBoolean());
    }

    @Test
    void loginNormalizesEmailAndIssuesIndependentSession() throws Exception {
        JsonNode registered = register();
        HttpResponse<String> response = call("POST", "/api/v1/auth/login", null, Map.of(
                "email", registered.at("/user/email").asText().toUpperCase(java.util.Locale.ROOT),
                "password", PASSWORD));
        assertEquals(200, response.statusCode(), response.body());
        JsonNode loggedIn = json(response);
        assertEquals(registered.path("user"), loggedIn.path("user"));
        assertNotEquals(token(registered), token(loggedIn));
        HttpResponse<String> me = call("GET", "/api/v1/auth/me", token(loggedIn), null);
        assertEquals(200, me.statusCode(), me.body());
        assertEquals(registered.path("user"), json(me));
    }

    @Test
    void duplicateCanonicalEmailReturnsConflictWithoutCreatingPartialAccount() throws Exception {
        JsonNode account = register();
        UUID userId = UUID.fromString(account.at("/user/id").asText());
        HttpResponse<String> duplicate = call("POST", "/api/v1/auth/register", null, Map.of(
                "email", account.at("/user/email").asText().toUpperCase(java.util.Locale.ROOT),
                "password", PASSWORD));
        assertEquals(409, duplicate.statusCode(), duplicate.body());
        assertSafeError(duplicate);
        assertEquals(1, jdbc.queryForObject(
                "select count(*) from student_profile where user_id = ?", Integer.class, userId));
        assertEquals(1, jdbc.queryForObject(
                "select count(*) from auth_session where user_id = ?", Integer.class, userId));
    }

    @Test
    void wrongPasswordAndUnknownAccountShareGenericAuthenticationError() throws Exception {
        JsonNode account = register();
        HttpResponse<String> wrong = call("POST", "/api/v1/auth/login", null, Map.of(
                "email", account.at("/user/email").asText(), "password", "IncorrectPassword!42"));
        HttpResponse<String> missing = call("POST", "/api/v1/auth/login", null,
                Map.of("email", email(), "password", "IncorrectPassword!42"));
        assertEquals(401, wrong.statusCode(), wrong.body());
        assertEquals(401, missing.statusCode(), missing.body());
        assertEquals(json(wrong).at("/error/code"), json(missing).at("/error/code"));
        assertSafeError(wrong);
        assertSafeError(missing);
    }

    @Test
    void protectedEndpointsRejectMissingAndInvalidCredentials() throws Exception {
        for (String path : new String[]{"/api/v1/auth/me", "/api/v1/students/me"}) {
            HttpResponse<String> missing = call("GET", path, null, null);
            assertEquals(401, missing.statusCode(), missing.body());
            assertSafeError(missing);
            HttpResponse<String> invalid = call("GET", path, "invalid-synthetic-token", null);
            assertEquals(401, invalid.statusCode(), invalid.body());
            assertSafeError(invalid);
        }
        assertEquals(401, call("PATCH", "/api/v1/students/me", null,
                Map.of("learningGoals", "Unauthorized modification")).statusCode());
        assertEquals(401, call("POST", "/api/v1/auth/logout", null, null).statusCode());
    }

    @Test
    void logoutRevokesOnlyPresentedSession() throws Exception {
        JsonNode account = register();
        JsonNode second = json(call("POST", "/api/v1/auth/login", null, Map.of(
                "email", account.at("/user/email").asText(), "password", PASSWORD)));
        HttpResponse<String> logout = call("POST", "/api/v1/auth/logout", token(account), null);
        assertEquals(204, logout.statusCode(), logout.body());
        assertTrue(logout.body().isEmpty());
        assertEquals(401, call("GET", "/api/v1/auth/me", token(account), null).statusCode());
        assertEquals(200, call("GET", "/api/v1/auth/me", token(second), null).statusCode());
        assertEquals(0, jdbc.queryForObject(
                "select count(*) from auth_session where token_hash = ?", Integer.class,
                sha256(token(account))));
    }

    @Test
    void expiredSessionCannotAuthenticate() throws Exception {
        JsonNode account = register();
        jdbc.update("update auth_session set created_at = current_timestamp - interval '2 days', "
                + "expires_at = current_timestamp - interval '1 second' "
                + "where token_hash = ?", sha256(token(account)));
        HttpResponse<String> expired = call("GET", "/api/v1/students/me", token(account), null);
        assertEquals(401, expired.statusCode(), expired.body());
        assertSafeError(expired);
    }

    @Test
    void profilePartialUpdatesPersistAndRemainIsolatedBetweenStudents() throws Exception {
        JsonNode first = register();
        JsonNode second = register();
        Map<String, Object> changes = Map.of(
                "educationalLevel", "Grade 6",
                "learningGoals", "Understand fractions",
                "subjectsOfInterest", java.util.List.of("math"),
                "learningPreferences", "Short worked examples",
                "onboardingComplete", true);
        HttpResponse<String> updated = call("PATCH", "/api/v1/students/me", token(first), changes);
        assertEquals(200, updated.statusCode(), updated.body());
        assertEquals("Grade 6", json(updated).path("educationalLevel").asText());
        assertTrue(json(updated).path("onboardingComplete").asBoolean());
        assertEquals("Understand fractions", jdbc.queryForObject(
                "select learning_goals from student_profile where user_id = ?", String.class,
                UUID.fromString(first.at("/user/id").asText())));

        HttpResponse<String> partial = call("PATCH", "/api/v1/students/me", token(first),
                Map.of("learningGoals", "Practise equivalent fractions"));
        assertEquals(200, partial.statusCode(), partial.body());
        JsonNode reloaded = json(call("GET", "/api/v1/students/me", token(first), null));
        assertEquals("Practise equivalent fractions", reloaded.path("learningGoals").asText());
        assertEquals("Short worked examples", reloaded.path("learningPreferences").asText());
        assertEquals("math", reloaded.path("subjectsOfInterest").path(0).asText());
        JsonNode other = json(call("GET", "/api/v1/students/me", token(second), null));
        assertEquals(second.at("/user/id").asText(), other.path("userId").asText());
        assertEquals("", other.path("learningGoals").asText());
        assertFalse(other.path("onboardingComplete").asBoolean());

        HttpResponse<String> spoof = call("PATCH", "/api/v1/students/me", token(first),
                Map.of("userId", second.at("/user/id").asText(), "learningGoals", "Injected"));
        assertEquals(422, spoof.statusCode(), spoof.body());
        assertEquals("", json(call("GET", "/api/v1/students/me", token(second), null))
                .path("learningGoals").asText());
        HttpResponse<String> cleared = call("PATCH", "/api/v1/students/me", token(first),
                mapper.createObjectNode().putNull("educationalLevel"));
        assertEquals(200, cleared.statusCode(), cleared.body());
        assertTrue(json(cleared).path("educationalLevel").isNull());
        assertEquals("Practise equivalent fractions", json(cleared).path("learningGoals").asText());
    }

    @Test
    void invalidRegistrationIsRejectedWithoutPersistingUser() throws Exception {
        String invalidEmail = email();
        HttpResponse<String> shortPassword = call("POST", "/api/v1/auth/register", null,
                Map.of("email", invalidEmail, "password", "short"));
        assertEquals(422, shortPassword.statusCode(), shortPassword.body());
        assertSafeError(shortPassword);
        assertEquals(0, jdbc.queryForObject(
                "select count(*) from app_user where email = ?", Integer.class, invalidEmail));
        HttpResponse<String> badEmail = call("POST", "/api/v1/auth/register", null,
                Map.of("email", "not-an-email", "password", PASSWORD));
        assertEquals(422, badEmail.statusCode(), badEmail.body());
        assertSafeError(badEmail);
    }

    @Test
    void bcryptByteLimitAndUnknownFieldsCannotBeBypassed() throws Exception {
        HttpResponse<String> byteOverflow = call("POST", "/api/v1/auth/register", null,
                Map.of("email", email(), "password", "\u00e9".repeat(40)));
        assertEquals(422, byteOverflow.statusCode(), byteOverflow.body());
        assertSafeError(byteOverflow);
        HttpResponse<String> injected = call("POST", "/api/v1/auth/register", null, Map.of(
                "email", email(), "password", PASSWORD, "role", "ADMIN"));
        assertEquals(422, injected.statusCode(), injected.body());
        assertSafeError(injected);
    }

    @Test
    void invalidProfileFieldsLeaveStoredProfileUnchanged() throws Exception {
        JsonNode account = register();
        HttpResponse<String> oversized = call("PATCH", "/api/v1/students/me", token(account),
                Map.of("learningGoals", "x".repeat(1001)));
        assertEquals(422, oversized.statusCode(), oversized.body());
        assertSafeError(oversized);
        HttpResponse<String> invalidNull = call("PATCH", "/api/v1/students/me", token(account),
                mapper.createObjectNode().putNull("learningGoals"));
        assertEquals(422, invalidNull.statusCode(), invalidNull.body());
        assertSafeError(invalidNull);
        assertEquals("", json(call("GET", "/api/v1/students/me", token(account), null))
                .path("learningGoals").asText());
    }

    @Test
    void profileRejectsScalarCoercionAndInvalidSubjectListsWithoutMutation() throws Exception {
        JsonNode account = register();
        Object[] invalidPatches = {
                Map.of("onboardingComplete", "true"),
                Map.of("learningGoals", 123),
                mapper.createObjectNode().set("subjectsOfInterest", mapper.createArrayNode().addNull()),
                Map.of("subjectsOfInterest", java.util.Collections.nCopies(21, "math")),
                Map.of("subjectsOfInterest", java.util.List.of("x".repeat(81)))
        };
        for (Object invalid : invalidPatches) {
            HttpResponse<String> rejected = call("PATCH", "/api/v1/students/me", token(account), invalid);
            assertEquals(422, rejected.statusCode(), rejected.body());
            assertSafeError(rejected);
        }
        JsonNode unchanged = json(call("GET", "/api/v1/students/me", token(account), null));
        assertFalse(unchanged.path("onboardingComplete").asBoolean());
        assertEquals("", unchanged.path("learningGoals").asText());
        assertEquals(0, unchanged.path("subjectsOfInterest").size());
    }

    @Test
    void registrationRejectsNumericEmailAndPasswordRatherThanCoercingToStrings() throws Exception {
        HttpResponse<String> numericEmail = call("POST", "/api/v1/auth/register", null,
                Map.of("email", 12345, "password", PASSWORD));
        assertEquals(422, numericEmail.statusCode(), numericEmail.body());
        assertSafeError(numericEmail);
        String unusedEmail = email();
        HttpResponse<String> numericPassword = call("POST", "/api/v1/auth/register", null,
                Map.of("email", unusedEmail, "password", 123456789012L));
        assertEquals(422, numericPassword.statusCode(), numericPassword.body());
        assertSafeError(numericPassword);
        assertEquals(0, jdbc.queryForObject(
                "select count(*) from app_user where email = ?", Integer.class, unusedEmail));
    }

    @Test
    void bearerAuthenticationSchemeIsCaseInsensitive() throws Exception {
        JsonNode account = register();
        HttpRequest request = HttpRequest.newBuilder(URI.create(
                        "http://localhost:" + port + "/api/v1/auth/me"))
                .timeout(Duration.ofSeconds(15))
                .header("Authorization", "bearer " + token(account))
                .GET().build();
        HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString());
        assertEquals(200, response.statusCode(), response.body());
        assertEquals(account.path("user"), json(response));
    }

    @Test
    void oversizedRequestIsRejectedBeforeRegistration() throws Exception {
        String unusedEmail = email();
        HttpResponse<String> response = call("POST", "/api/v1/auth/register", null,
                Map.of("email", unusedEmail, "password", PASSWORD, "padding", "x".repeat(20_000)));
        assertEquals(413, response.statusCode(), response.body());
        assertSafeError(response);
        assertEquals(0, jdbc.queryForObject(
                "select count(*) from app_user where email = ?", Integer.class, unusedEmail));
    }

    @Test
    void browserCorsAllowsOnlyConfiguredFrontendOrigin() throws Exception {
        HttpResponse<String> allowed = preflight("http://localhost:3000");
        assertTrue(allowed.statusCode() >= 200 && allowed.statusCode() < 300, allowed.body());
        assertEquals("http://localhost:3000", allowed.headers()
                .firstValue("Access-Control-Allow-Origin").orElseThrow());
        HttpResponse<String> denied = preflight("https://untrusted.example");
        assertEquals(403, denied.statusCode(), denied.body());
        assertTrue(denied.headers().firstValue("Access-Control-Allow-Origin").isEmpty());
        assertSafeError(denied);
        assertTrue(denied.headers().firstValue("Cache-Control").orElseThrow().contains("no-store"));
        assertEquals(json(denied).at("/error/requestId").asText(),
                denied.headers().firstValue("X-Request-ID").orElseThrow());
    }

    private JsonNode register() throws Exception {
        HttpResponse<String> response = call("POST", "/api/v1/auth/register", null,
                Map.of("email", email(), "password", PASSWORD));
        assertEquals(201, response.statusCode(), response.body());
        return json(response);
    }

    private HttpResponse<String> call(String method, String path, String bearer, Object body)
            throws Exception {
        HttpRequest.Builder request = HttpRequest.newBuilder(URI.create("http://localhost:" + port + path))
                .timeout(Duration.ofSeconds(15)).header("Accept", "application/json");
        if (bearer != null) {
            request.header("Authorization", "Bearer " + bearer);
        }
        if (body != null) {
            request.header("Content-Type", "application/json")
                    .method(method, HttpRequest.BodyPublishers.ofString(mapper.writeValueAsString(body)));
        } else {
            request.method(method, HttpRequest.BodyPublishers.noBody());
        }
        return client.send(request.build(), HttpResponse.BodyHandlers.ofString());
    }

    private HttpResponse<String> preflight(String origin) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create(
                "http://localhost:" + port + "/api/v1/students/me"))
                .timeout(Duration.ofSeconds(15))
                .header("Origin", origin)
                .header("Access-Control-Request-Method", "PATCH")
                .header("Access-Control-Request-Headers", "authorization,content-type")
                .method("OPTIONS", HttpRequest.BodyPublishers.noBody()).build();
        return client.send(request, HttpResponse.BodyHandlers.ofString());
    }

    private JsonNode json(HttpResponse<String> response) throws Exception {
        return mapper.readTree(response.body());
    }

    private void assertSafeError(HttpResponse<String> response) throws Exception {
        JsonNode body = json(response);
        assertTrue(body.path("error").isObject(), response.body());
        assertFalse(body.at("/error/code").asText().isBlank(), response.body());
        UUID.fromString(body.at("/error/requestId").asText());
        assertFalse(response.body().contains(PASSWORD));
        assertFalse(response.body().contains("password_hash"));
        assertFalse(response.body().contains("org.springframework"));
        assertFalse(response.body().contains("Exception"));
        assertFalse(response.body().contains("stackTrace"));
    }

    private static String email() {
        return "synthetic-" + UUID.randomUUID() + "@example.test";
    }

    private static String token(JsonNode account) {
        return account.path("accessToken").asText();
    }

    private static String sha256(String value) throws Exception {
        return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                .digest(value.getBytes(StandardCharsets.US_ASCII)));
    }
}
