package com.mentoros.backend.profile;

import com.fasterxml.jackson.annotation.JsonSetter;
import com.fasterxml.jackson.annotation.Nulls;
import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import java.util.List;

public class ProfilePatch {
    @Size(max = 80)
    @Schema(nullable = true)
    private String educationalLevel;
    private boolean educationalLevelPresent;
    @Size(max = 1000)
    private String learningGoals;
    @Size(max = 20)
    private List<@NotBlank @Size(max = 80) String> subjectsOfInterest;
    @Size(max = 1000)
    private String learningPreferences;
    private Boolean onboardingComplete;

    @JsonSetter("educationalLevel")
    public void setEducationalLevel(String value) {
        educationalLevel = value;
        educationalLevelPresent = true;
    }

    @JsonSetter(value = "learningGoals", nulls = Nulls.FAIL)
    public void setLearningGoals(String value) {
        learningGoals = value;
    }

    @JsonSetter(value = "subjectsOfInterest", nulls = Nulls.FAIL, contentNulls = Nulls.FAIL)
    public void setSubjectsOfInterest(List<String> value) {
        subjectsOfInterest = List.copyOf(value);
    }

    @JsonSetter(value = "learningPreferences", nulls = Nulls.FAIL)
    public void setLearningPreferences(String value) {
        learningPreferences = value;
    }

    @JsonSetter(value = "onboardingComplete", nulls = Nulls.FAIL)
    public void setOnboardingComplete(Boolean value) {
        onboardingComplete = value;
    }

    public String getEducationalLevel() { return educationalLevel; }
    public boolean hasEducationalLevel() { return educationalLevelPresent; }
    public String getLearningGoals() { return learningGoals; }
    public List<String> getSubjectsOfInterest() { return subjectsOfInterest; }
    public String getLearningPreferences() { return learningPreferences; }
    public Boolean getOnboardingComplete() { return onboardingComplete; }
}
