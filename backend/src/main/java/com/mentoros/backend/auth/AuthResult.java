package com.mentoros.backend.auth;

public record AuthResult(String accessToken, String tokenType, long expiresIn, UserView user) {}
