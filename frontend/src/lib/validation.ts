import type { components } from "../types/api";

type ProfilePatch = components["schemas"]["ProfilePatch"];
export type FieldErrors = Partial<Record<string, string>>;

/** Mirrors the Java password byte limit; never trims or transforms a password. */
export function validateCredentials(
  email: string,
  password: string,
): FieldErrors {
  const errors: FieldErrors = {};
  if (!email.trim() || email.length > 254 || !/^[^\s@]+@[^\s@]+$/.test(email)) {
    errors.email = "Enter a valid email address (up to 254 characters).";
  }
  const bytes = new TextEncoder().encode(password).length;
  if (bytes < 12 || bytes > 72 || password.length > 72) {
    errors.password = "Use a password between 12 and 72 UTF-8 bytes.";
  }
  return errors;
}

export function validateProfile(patch: ProfilePatch): FieldErrors {
  const errors: FieldErrors = {};
  if (patch.educationalLevel != null && patch.educationalLevel.length > 80) {
    errors.educationalLevel = "Use up to 80 characters.";
  }
  if (patch.learningGoals !== undefined && patch.learningGoals.length > 1000) {
    errors.learningGoals = "Use up to 1,000 characters.";
  }
  if (
    patch.learningPreferences !== undefined &&
    patch.learningPreferences.length > 1000
  ) {
    errors.learningPreferences = "Use up to 1,000 characters.";
  }
  if (
    patch.subjectsOfInterest !== undefined &&
    (patch.subjectsOfInterest.length > 20 ||
      patch.subjectsOfInterest.some(
        (subject) => !subject.trim() || subject.length > 80,
      ))
  ) {
    errors.subjectsOfInterest =
      "Choose up to 20 subjects, each between 1 and 80 characters.";
  }
  return errors;
}
