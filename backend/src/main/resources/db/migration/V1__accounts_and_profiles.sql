CREATE TABLE app_user (
    id uuid PRIMARY KEY,
    email varchar(254) NOT NULL UNIQUE,
    password_hash varchar(100) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT normalized_email CHECK (email = lower(email) AND email = btrim(email))
);

CREATE TABLE student_profile (
    user_id uuid PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE,
    educational_level varchar(80),
    learning_goals varchar(1000) NOT NULL DEFAULT '',
    subjects_of_interest jsonb NOT NULL DEFAULT '[]'::jsonb,
    learning_preferences varchar(1000) NOT NULL DEFAULT '',
    onboarding_complete boolean NOT NULL DEFAULT false,
    updated_at timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT subjects_are_array CHECK (jsonb_typeof(subjects_of_interest) = 'array')
);

CREATE TABLE auth_session (
    token_hash char(64) PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    CONSTRAINT positive_session_lifetime CHECK (expires_at > created_at)
);
CREATE INDEX auth_session_user_idx ON auth_session(user_id);
CREATE INDEX auth_session_expiry_idx ON auth_session(expires_at);
