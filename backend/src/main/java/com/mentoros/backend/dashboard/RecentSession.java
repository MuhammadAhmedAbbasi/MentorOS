package com.mentoros.backend.dashboard;

import java.time.Instant;
import java.util.UUID;

public record RecentSession(UUID id, UUID topicId, String topicCode, String title, String status,
                            long version, Instant createdAt, Instant updatedAt) {}
