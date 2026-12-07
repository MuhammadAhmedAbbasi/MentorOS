package com.mentoros.backend.dashboard;

import java.util.List;

public record ProgressView(List<TopicProgress> topics, int totalAttempts, int correctAttempts,
                           int incorrectAttempts, int ambiguousAttempts) {
    public ProgressView { topics = List.copyOf(topics); }
}
