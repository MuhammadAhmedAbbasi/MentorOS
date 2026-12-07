package com.mentoros.backend.config;

import java.net.URI;
import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties("app")
public record BackendProperties(List<String> allowedOrigins, int authRequestsPerMinute) {
    public BackendProperties {
        allowedOrigins = List.copyOf(allowedOrigins);
        for (String origin : allowedOrigins) {
            URI uri = URI.create(origin);
            if (!("http".equals(uri.getScheme()) || "https".equals(uri.getScheme()))
                    || uri.getHost() == null || uri.getUserInfo() != null
                    || uri.getQuery() != null || uri.getFragment() != null
                    || (uri.getPath() != null && !uri.getPath().isEmpty())) {
                throw new IllegalArgumentException("Configure explicit frontend origins");
            }
        }
        if (authRequestsPerMinute < 1 || authRequestsPerMinute > 1000) {
            throw new IllegalArgumentException("Invalid authentication request limit");
        }
    }
}
