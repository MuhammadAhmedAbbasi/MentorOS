package com.mentoros.backend.common;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.ConstraintViolationException;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.servlet.resource.NoResourceFoundException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.method.annotation.HandlerMethodValidationException;

@RestControllerAdvice
public class ApiErrors {
    public record Detail(String code, String requestId) {}
    public record Envelope(Detail error) {}

    public static Envelope body(String code, HttpServletRequest request) {
        return new Envelope(new Detail(code, (String) request.getAttribute("requestId")));
    }

    @ExceptionHandler(ApiException.class)
    ResponseEntity<Envelope> domain(ApiException exception, HttpServletRequest request) {
        return ResponseEntity.status(exception.status()).body(body(exception.code(), request));
    }

    @ExceptionHandler({MethodArgumentNotValidException.class, HttpMessageNotReadableException.class,
            ConstraintViolationException.class, MethodArgumentTypeMismatchException.class,
            HandlerMethodValidationException.class})
    ResponseEntity<Envelope> invalid(Exception exception, HttpServletRequest request) {
        return ResponseEntity.unprocessableEntity().body(body("invalid_request", request));
    }

    @ExceptionHandler(NoResourceFoundException.class)
    ResponseEntity<Envelope> missing(HttpServletRequest request) {
        return ResponseEntity.status(404).body(body("not_found", request));
    }

    @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
    ResponseEntity<Envelope> method(HttpServletRequest request) {
        return ResponseEntity.status(405).body(body("method_not_allowed", request));
    }

    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    ResponseEntity<Envelope> media(HttpServletRequest request) {
        return ResponseEntity.status(415).body(body("unsupported_media_type", request));
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<Envelope> unexpected(Exception exception, HttpServletRequest request) {
        // Never serialize SQL/driver messages, credentials, rejected bodies or stack traces.
        return ResponseEntity.internalServerError().body(body("internal_error", request));
    }
}
