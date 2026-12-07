package com.mentoros.backend.config;

import com.mentoros.backend.auth.AuthService;
import com.mentoros.backend.common.ApiErrors;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.List;
import org.springframework.dao.DataAccessException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.web.filter.OncePerRequestFilter;

public class BearerAuthenticationFilter extends OncePerRequestFilter {
    private final AuthService auth;
    private final ObjectMapper mapper;
    public BearerAuthenticationFilter(AuthService auth, ObjectMapper mapper) {
        this.auth = auth;
        this.mapper = mapper;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response,
                                    FilterChain chain) throws ServletException, IOException {
        String authorization = request.getHeader("Authorization");
        if (authorization != null && authorization.regionMatches(true, 0, "Bearer ", 0, 7)
                && authorization.length() <= 128) {
            try {
                auth.authenticate(authorization.substring(7)).ifPresent(userId ->
                        SecurityContextHolder.getContext().setAuthentication(
                                new UsernamePasswordAuthenticationToken(userId, null, List.of())));
            } catch (DataAccessException exception) {
                response.setStatus(503);
                response.setContentType("application/json");
                mapper.writeValue(response.getOutputStream(), ApiErrors.body("database_unavailable", request));
                return;
            }
        }
        chain.doFilter(request, response);
    }
}
