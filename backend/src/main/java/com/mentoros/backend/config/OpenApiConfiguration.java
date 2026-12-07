package com.mentoros.backend.config;

import io.swagger.v3.oas.models.Components;
import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.oas.models.info.Info;
import io.swagger.v3.oas.models.media.Content;
import io.swagger.v3.oas.models.media.MediaType;
import io.swagger.v3.oas.models.media.ObjectSchema;
import io.swagger.v3.oas.models.media.StringSchema;
import io.swagger.v3.oas.models.media.Schema;
import io.swagger.v3.oas.models.responses.ApiResponse;
import io.swagger.v3.oas.models.security.SecurityScheme;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.springdoc.core.customizers.OpenApiCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenApiConfiguration {
    @Bean OpenAPI backendOpenApi() {
        return new OpenAPI().info(new Info().title("MentorOS student backend").version("1.0.0")
                .description("Java student backend: accounts, profiles, authored teaching sessions, verified assessments and persisted progress."))
                .components(new Components().addSecuritySchemes("studentBearer",
                        new SecurityScheme().type(SecurityScheme.Type.HTTP).scheme("bearer")
                                .description("Opaque student session token; expires after 24 hours; logout revokes.")));
    }

    @Bean OpenApiCustomizer errorsAndRequiredFields() {
        return openApi -> {
            var detail = new ObjectSchema().addProperty("code", new StringSchema())
                    .addProperty("requestId", new StringSchema().format("uuid"));
            detail.setRequired(List.of("code", "requestId"));
            var envelope = new ObjectSchema().addProperty("error", detail);
            envelope.setRequired(List.of("error"));
            openApi.getComponents().addSchemas("ApiError", envelope);
            for (String name : List.of("AuthResult", "UserView", "ProfileView")) {
                var schema = openApi.getComponents().getSchemas().get(name);
                if (schema != null && schema.getProperties() != null) {
                    schema.setRequired(List.copyOf(schema.getProperties().keySet()));
                }
            }
            for (var entry : openApi.getComponents().getSchemas().entrySet()) {
                if(entry.getValue().getProperties()!=null) entry.getValue().setAdditionalProperties(false);
                if (!Set.of("CredentialsRequest", "ProfilePatch", "CreateSession", "Assign", "Close", "SendMessage", "Answer")
                        .contains(entry.getKey()) && entry.getValue().getProperties()!=null) {
                    entry.getValue().setRequired(List.copyOf(entry.getValue().getProperties().keySet()));
                }
            }
            // Swagger's nullable annotation on a referenced type can serialize as
            // {$ref:object,type:null}, an impossible intersection in OpenAPI3.1.
            for (var pair : List.of(new String[]{"SessionView","activeAssignment"},
                    new String[]{"MessageView","teaching"}, new String[]{"TurnResult","assessment"},
                    new String[]{"TurnResult","progress"})) {
                Schema<?> parent=openApi.getComponents().getSchemas().get(pair[0]);
                if(parent!=null && parent.getProperties()!=null) {
                    Schema<?> property=(Schema<?>)parent.getProperties().get(pair[1]);
                    if(property!=null && property.get$ref()!=null) {
                        Schema<Object> nullable=new Schema<>();
                        Schema<Object> nullValue=new Schema<>(); nullValue.setTypes(Set.of("null"));
                        nullable.setAnyOf(List.of(new Schema<>().$ref(property.get$ref()),nullValue));
                        parent.getProperties().put(pair[1],nullable);
                    }
                }
            }
            Schema<?> sendMessage=openApi.getComponents().getSchemas().get("SendMessage");
            if(sendMessage!=null) {
                Schema<?> action=(Schema<?>)sendMessage.getProperties().get("requestedAction");
                if(action!=null && action.getEnum()!=null && !action.getEnum().contains(null)) {
                    action.addEnumItemObject(null);
                }
            }
            Map<String, String> descriptions = Map.ofEntries(
                    Map.entry("401", "Missing, expired, revoked or invalid student bearer session"),
                    Map.entry("403", "Origin or access denied"), Map.entry("404", "Resource unavailable"),
                    Map.entry("409", "Duplicate email, stale session/learning version, assignment or submission conflict"),
                    Map.entry("413", "Request exceeds 16 KiB"),
                    Map.entry("422", "Invalid JSON, unknown fields or bounded field validation"),
                    Map.entry("429", "Authentication rate limit; Retry-After header is seconds"),
                    Map.entry("500", "Sanitized internal error"), Map.entry("502", "AI response failed validation"),
                    Map.entry("503", "Database or AI unavailable or AI admission limit"),
                    Map.entry("504", "AI complete-response deadline exceeded"));
            openApi.getPaths().forEach((path, item) -> item.readOperations().forEach(operation -> {
                for (var entry : descriptions.entrySet()) {
                    String status = entry.getKey();
                    if (status.equals("429") && !(path.endsWith("/register") || path.endsWith("/login"))) continue;
                    operation.getResponses().addApiResponse(status, new ApiResponse()
                            .description(entry.getValue()).content(new Content().addMediaType(
                                    "application/json", new MediaType().schema(
                                            new ObjectSchema().$ref("#/components/schemas/ApiError")))));
                }
            }));
        };
    }
}
