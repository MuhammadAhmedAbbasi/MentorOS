package com.mentoros.backend.auth;

import com.mentoros.backend.common.ApiException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.sql.Timestamp;
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.UUID;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuthService {
    private static final long SESSION_SECONDS = 86_400;
    private final JdbcTemplate jdbc;
    private final PasswordEncoder passwords;
    private final SecureRandom random = new SecureRandom();
    private final String dummyPasswordHash;

    public AuthService(JdbcTemplate jdbc, PasswordEncoder passwords) {
        this.jdbc = jdbc;
        this.passwords = passwords;
        this.dummyPasswordHash = passwords.encode("unusable-account-password");
    }

    @Transactional
    public AuthResult register(String email, String password) {
        String normalizedEmail = normalizeEmail(email);
        if (!validPasswordLength(password)) {
            throw new ApiException(422, "invalid_request");
        }
        UUID id = UUID.randomUUID();
        Instant now = Instant.now().truncatedTo(ChronoUnit.MICROS);
        String passwordHash = passwords.encode(password);
        try {
            jdbc.update("INSERT INTO app_user(id, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                    id, normalizedEmail, passwordHash, Timestamp.from(now));
        } catch (DuplicateKeyException exception) {
            throw new ApiException(409, "email_already_registered");
        }
        jdbc.update("INSERT INTO student_profile(user_id, updated_at) VALUES (?, ?)",
                id, Timestamp.from(now));
        return issueSession(new UserView(id, normalizedEmail, now), now);
    }

    @Transactional
    public AuthResult login(String email, String password) {
        if (!validPasswordLength(password)) {
            throw new ApiException(401, "invalid_credentials");
        }
        String normalizedEmail = normalizeEmail(email);
        List<LoginUser> users = jdbc.query(
                "SELECT id, email, password_hash, created_at FROM app_user WHERE email = ?",
                (row, index) -> new LoginUser(
                        new UserView(row.getObject("id", UUID.class), row.getString("email"),
                                row.getTimestamp("created_at").toInstant()),
                        row.getString("password_hash")), normalizedEmail);
        String hash = users.isEmpty() ? dummyPasswordHash : users.getFirst().passwordHash();
        boolean passwordMatches = passwords.matches(password, hash);
        if (users.isEmpty() || !passwordMatches) {
            throw new ApiException(401, "invalid_credentials");
        }
        return issueSession(users.getFirst().user(), Instant.now());
    }

    public Optional<UUID> authenticate(String opaqueToken) {
        if (!validToken(opaqueToken)) {
            return Optional.empty();
        }
        return jdbc.query("SELECT user_id FROM auth_session WHERE token_hash = ? "
                        + "AND expires_at > CURRENT_TIMESTAMP",
                (row, index) -> row.getObject("user_id", UUID.class), hashToken(opaqueToken))
                .stream().findFirst();
    }

    public void logout(String opaqueToken) {
        if (validToken(opaqueToken)) {
            jdbc.update("DELETE FROM auth_session WHERE token_hash = ?", hashToken(opaqueToken));
        }
    }

    public UserView currentUser(UUID userId) {
        if (userId == null) {
            throw new ApiException(401, "unauthorized");
        }
        return jdbc.query("SELECT id, email, created_at FROM app_user WHERE id = ?",
                        (row, index) -> new UserView(row.getObject("id", UUID.class),
                                row.getString("email"), row.getTimestamp("created_at").toInstant()),
                        userId)
                .stream().findFirst().orElseThrow(() -> new ApiException(401, "unauthorized"));
    }

    private AuthResult issueSession(UserView user, Instant now) {
        byte[] bytes = new byte[32];
        random.nextBytes(bytes);
        String token = Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
        jdbc.update("INSERT INTO auth_session(token_hash, user_id, created_at, expires_at) "
                        + "VALUES (?, ?, ?, ?)", hashToken(token), user.id(), Timestamp.from(now),
                Timestamp.from(now.plusSeconds(SESSION_SECONDS)));
        return new AuthResult(token, "Bearer", SESSION_SECONDS, user);
    }

    private static String normalizeEmail(String email) {
        if (email == null) {
            throw new ApiException(422, "invalid_request");
        }
        String normalized = email.strip().toLowerCase(Locale.ROOT);
        if (normalized.isEmpty() || normalized.length() > 254 || !normalized.contains("@")) {
            throw new ApiException(422, "invalid_request");
        }
        return normalized;
    }

    private static boolean validPasswordLength(String password) {
        if (password == null) {
            return false;
        }
        int bytes = password.getBytes(StandardCharsets.UTF_8).length;
        return bytes >= 12 && bytes <= 72;
    }

    private static boolean validToken(String token) {
        return token != null && token.matches("[A-Za-z0-9_-]{43}");
    }

    private static String hashToken(String token) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(token.getBytes(StandardCharsets.US_ASCII));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("Required digest algorithm unavailable");
        }
    }

    private record LoginUser(UserView user, String passwordHash) {}
}
