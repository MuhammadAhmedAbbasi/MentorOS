package com.mentoros.backend.ai;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.mentoros.backend.common.ApiException;
import jakarta.annotation.PreDestroy;
import java.io.ByteArrayOutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Flow;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/** Authenticated, bounded transport; calculated proposals remain uncommitted on return. */
@Component
public class AiClient implements AutoCloseable {
    private static final int MAX_BYTES = 262_144;
    private final ObjectMapper mapper;
    private final URI endpoint;
    private final String token;
    private final int timeoutSeconds;
    private final HttpClient http;
    private final Semaphore admission = new Semaphore(4);

    public AiClient(ObjectMapper mapper,
            @Value("${app.ai.base-url:http://localhost:8001}") String baseUrl,
            @Value("${app.ai.service-token:}") String serviceToken,
            @Value("${app.ai.timeout-seconds:12}") int timeoutSeconds) {
        this.mapper = mapper;
        URI base = URI.create(baseUrl);
        if (!("http".equals(base.getScheme()) || "https".equals(base.getScheme()))
                || base.getHost() == null || base.getUserInfo() != null || base.getQuery() != null
                || base.getFragment() != null || (base.getPath() != null
                && !base.getPath().isEmpty() && !base.getPath().equals("/"))) {
            throw new IllegalArgumentException("Configure an HTTP service origin without credentials");
        }
        if (timeoutSeconds < 1 || timeoutSeconds > 30) {
            throw new IllegalArgumentException("AI timeout must be 1..30 seconds");
        }
        this.endpoint = base.resolve("/internal/v1/tutoring/adapt");
        this.token = serviceToken;
        this.timeoutSeconds = timeoutSeconds;
        this.http = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3))
                // Uvicorn's h11 server does not support Java's cleartext HTTP/2 upgrade.
                // Pin the documented HTTP/1.1 transport so POST bodies survive that boundary.
                .version(HttpClient.Version.HTTP_1_1)
                .followRedirects(HttpClient.Redirect.NEVER).build();
    }

    public JsonNode adapt(ObjectNode request) {
        if (token == null || token.strip().length() < 32) {
            throw new ApiException(503, "ai_not_configured");
        }
        if (!admission.tryAcquire()) { throw new ApiException(503, "ai_busy"); }
        CompletableFuture<HttpResponse<byte[]>> pending = null;
        try {
            byte[] body = mapper.writeValueAsBytes(request);
            if (body.length > MAX_BYTES) { throw new ApiException(502, "ai_invalid_request"); }
            HttpRequest outbound = HttpRequest.newBuilder(endpoint)
                    .timeout(Duration.ofSeconds(timeoutSeconds))
                    .header("Authorization", "Bearer " + token)
                    .header("Content-Type", "application/json")
                    .header("Accept", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofByteArray(body)).build();
            pending = http.sendAsync(outbound, info -> new BoundedBodySubscriber(
                    info.headers().firstValueAsLong("Content-Length").orElse(0) > MAX_BYTES));
            // Includes receipt of every body byte, unlike ofInputStream plus request timeout.
            HttpResponse<byte[]> response = pending.get(timeoutSeconds, TimeUnit.SECONDS);
            if (response.statusCode() != 200) { throw new ApiException(503, "ai_unavailable"); }
            String contentType = response.headers().firstValue("Content-Type").orElse("");
            if (!contentType.toLowerCase(java.util.Locale.ROOT).startsWith("application/json")) {
                throw new ApiException(502, "ai_invalid_response");
            }
            JsonNode result = mapper.readTree(response.body());
            AdaptiveResponseValidator.validate(request, result);
            return result;
        } catch (TimeoutException exception) {
            throw new ApiException(504, "ai_timeout");
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new ApiException(503, "ai_unavailable");
        } catch (ExecutionException exception) {
            if (exception.getCause() instanceof java.net.http.HttpTimeoutException) {
                throw new ApiException(504, "ai_timeout");
            }
            if (exception.getCause() instanceof ResponseTooLargeException) {
                throw new ApiException(502, "ai_invalid_response");
            }
            throw new ApiException(503, "ai_unavailable");
        } catch (ApiException exception) {
            throw exception;
        } catch (Exception exception) {
            // Never expose raw provider/HTTP/JSON exception messages or returned bodies.
            throw new ApiException(502, "ai_invalid_response");
        } finally {
            if (pending != null && !pending.isDone()) { pending.cancel(true); }
            admission.release();
        }
    }

    @PreDestroy
    public void close() { http.close(); }

    private static class ResponseTooLargeException extends RuntimeException {}

    private static class BoundedBodySubscriber implements HttpResponse.BodySubscriber<byte[]> {
        private final CompletableFuture<byte[]> body = new CompletableFuture<>();
        private final ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        private Flow.Subscription subscription;
        BoundedBodySubscriber(boolean tooLarge) {
            if (tooLarge) { body.completeExceptionally(new ResponseTooLargeException()); }
        }
        public CompletionStage<byte[]> getBody() { return body; }
        public void onSubscribe(Flow.Subscription value) {
            subscription = value;
            if (body.isCompletedExceptionally()) { value.cancel(); return; }
            value.request(1);
        }
        public void onNext(List<ByteBuffer> buffers) {
            for (ByteBuffer buffer : buffers) {
                if (buffer.remaining() > MAX_BYTES - bytes.size()) {
                    subscription.cancel();
                    body.completeExceptionally(new ResponseTooLargeException());
                    return;
                }
                byte[] chunk = new byte[buffer.remaining()];
                buffer.get(chunk);
                bytes.writeBytes(chunk);
            }
            subscription.request(1);
        }
        public void onError(Throwable error) { body.completeExceptionally(error); }
        public void onComplete() { body.complete(bytes.toByteArray()); }
    }
}
