"""Key-free service errors. HTTP handlers use fixed messages, never exception text."""


class MentorOSError(Exception):
    code = "internal_error"
    status_code = 500

    def __init__(self, message: str = "Operation failed"):
        self.message = message
        super().__init__(message)


class SessionNotFoundError(MentorOSError):
    code = "context_unavailable"
    status_code = 404


class ContextMismatchError(MentorOSError):
    code = "context_mismatch"
    status_code = 403


class BackendUnavailableError(MentorOSError):
    code = "backend_unavailable"
    status_code = 503


class LLMInvocationError(MentorOSError):
    code = "llm_invocation_failed"
    status_code = 503


class AssessmentError(MentorOSError):
    code = "assessment_configuration_invalid"
    status_code = 422


class AttemptAlreadyObservedError(MentorOSError):
    code = "attempt_already_observed"
    status_code = 409
