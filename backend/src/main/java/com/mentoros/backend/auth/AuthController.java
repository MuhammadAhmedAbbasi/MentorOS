package com.mentoros.backend.auth;

import com.mentoros.backend.common.ApiException;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import jakarta.validation.Valid;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/auth")
public class AuthController {
    private final AuthService auth;

    public AuthController(AuthService auth) {
        this.auth = auth;
    }

    @PostMapping("/register")
    @ResponseStatus(HttpStatus.CREATED)
    public AuthResult register(@Valid @RequestBody CredentialsRequest request) {
        return auth.register(request.email(), request.password());
    }

    @PostMapping("/login")
    public AuthResult login(@Valid @RequestBody CredentialsRequest request) {
        return auth.login(request.email(), request.password());
    }

    @PostMapping("/logout")
    @SecurityRequirement(name = "studentBearer")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void logout(@RequestHeader(value = "Authorization", required = false) String header) {
        if (header == null || !header.regionMatches(true, 0, "Bearer ", 0, 7)) {
            throw new ApiException(401, "unauthorized");
        }
        auth.logout(header.substring(7));
    }

    @GetMapping("/me")
    @SecurityRequirement(name = "studentBearer")
    public UserView me(@AuthenticationPrincipal UUID userId) {
        return auth.currentUser(userId);
    }
}
