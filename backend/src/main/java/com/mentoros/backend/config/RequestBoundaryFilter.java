package com.mentoros.backend.config;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.mentoros.backend.common.ApiErrors;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;
import jakarta.servlet.http.HttpServletResponse;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import org.springframework.web.filter.OncePerRequestFilter;

/** Bounded in-process development abuse control; gateways must enforce distributed limits. */
public class RequestBoundaryFilter extends OncePerRequestFilter {
    private static final int MAX_BODY = 16_384;
    private final ObjectMapper mapper;
    private final int requestsPerMinute;
    private final Map<String, Window> windows = new HashMap<>();
    private record Window(long minute, int count) {}

    public RequestBoundaryFilter(ObjectMapper mapper, int requestsPerMinute) {
        this.mapper = mapper;
        this.requestsPerMinute = requestsPerMinute;
    }

    private synchronized boolean admitted(String address) {
        long minute = Instant.now().getEpochSecond() / 60;
        windows.entrySet().removeIf(entry -> entry.getValue().minute() != minute);
        Window previous = windows.get(address);
        if (previous == null && windows.size() >= 10_000) { return false; }
        int count = previous == null ? 1 : previous.count() + 1;
        windows.put(address, new Window(minute, Math.min(count, requestsPerMinute + 1)));
        return count <= requestsPerMinute;
    }

    private void reject(HttpServletRequest request, HttpServletResponse response, int status,
                        String code) throws IOException {
        response.setStatus(status);
        response.setContentType("application/json");
        mapper.writeValue(response.getOutputStream(), ApiErrors.body(code, request));
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response,
                                    FilterChain chain) throws ServletException, IOException {
        // Generate our own trace: do not reflect arbitrary client identifiers into logs or errors.
        String requestId = UUID.randomUUID().toString();
        request.setAttribute("requestId", requestId);
        response.setHeader("X-Request-ID", requestId);
        response.setHeader("Cache-Control", "no-store");
        String path = request.getServletPath();
        if ("POST".equals(request.getMethod())
                && (path.equals("/api/v1/auth/login") || path.equals("/api/v1/auth/register"))
                && !admitted(request.getRemoteAddr())) {
            response.setHeader("Retry-After", "60");
            reject(request, response, 429, "rate_limited");
            return;
        }
        if (path.startsWith("/api/") && ("POST".equals(request.getMethod())
                || "PATCH".equals(request.getMethod()))) {
            if (request.getContentLengthLong() > MAX_BODY) {
                reject(request, response, 413, "request_too_large");
                return;
            }
            byte[] data = request.getInputStream().readNBytes(MAX_BODY + 1);
            if (data.length > MAX_BODY) {
                reject(request, response, 413, "request_too_large");
                return;
            }
            chain.doFilter(new HttpServletRequestWrapper(request) {
                @Override public ServletInputStream getInputStream() {
                    ByteArrayInputStream input = new ByteArrayInputStream(data);
                    return new ServletInputStream() {
                        @Override public int read() { return input.read(); }
                        @Override public boolean isFinished() { return input.available() == 0; }
                        @Override public boolean isReady() { return true; }
                        @Override public void setReadListener(ReadListener listener) {
                            throw new UnsupportedOperationException("Synchronous JSON requests only");
                        }
                    };
                }
            }, response);
        } else {
            chain.doFilter(request, response);
        }
    }
}
