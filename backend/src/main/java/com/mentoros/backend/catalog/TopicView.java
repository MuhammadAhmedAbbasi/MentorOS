package com.mentoros.backend.catalog;

import java.util.UUID;

public record TopicView(UUID id, UUID subjectId, String code, String name,
                        boolean teachingSupported) {}
