CREATE TABLE subject (
 id uuid PRIMARY KEY, code varchar(64) NOT NULL UNIQUE, name varchar(120) NOT NULL
);
CREATE TABLE topic (
 id uuid PRIMARY KEY, subject_id uuid NOT NULL REFERENCES subject(id),
 code varchar(64) NOT NULL, name varchar(120) NOT NULL,
 teaching_supported boolean NOT NULL DEFAULT false, UNIQUE(subject_id,code)
);
CREATE TABLE exercise (
 id uuid PRIMARY KEY, topic_id uuid NOT NULL REFERENCES topic(id),
 question varchar(1000) NOT NULL, reference_expression varchar(256) NOT NULL,
 difficulty integer NOT NULL CHECK(difficulty BETWEEN 1 AND 10),
 error_patterns jsonb NOT NULL DEFAULT '[]', safe_hints jsonb NOT NULL DEFAULT '[]',
 CHECK(jsonb_typeof(error_patterns)='array'), CHECK(jsonb_typeof(safe_hints)='array')
);
CREATE TABLE teaching_session (
 id uuid PRIMARY KEY, sequence bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
 student_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
 topic_id uuid NOT NULL REFERENCES topic(id), title varchar(120) NOT NULL,
 status varchar(16) NOT NULL DEFAULT 'active' CHECK(status IN('active','closed')),
 version bigint NOT NULL DEFAULT 0 CHECK(version>=0),
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(id,student_id)
);
CREATE INDEX teaching_session_owner_sequence ON teaching_session(student_id,sequence);
CREATE TABLE exercise_assignment (
 id uuid PRIMARY KEY, session_id uuid NOT NULL REFERENCES teaching_session(id) ON DELETE CASCADE,
 exercise_id uuid NOT NULL REFERENCES exercise(id), active boolean NOT NULL DEFAULT true,
 hints_used integer NOT NULL DEFAULT 0 CHECK(hints_used BETWEEN 0 AND 1000000),
 created_at timestamptz NOT NULL DEFAULT now(), UNIQUE(id,session_id,exercise_id)
);
CREATE UNIQUE INDEX one_active_assignment ON exercise_assignment(session_id) WHERE active;
CREATE TABLE conversation_message (
 id uuid PRIMARY KEY, sequence bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
 session_id uuid NOT NULL REFERENCES teaching_session(id) ON DELETE CASCADE,
 role varchar(16) NOT NULL CHECK(role IN('student','assistant')),
 content varchar(4000) NOT NULL, source_metadata jsonb,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX message_session_sequence ON conversation_message(session_id,sequence);
CREATE TABLE student_learning_revision (
 student_id uuid PRIMARY KEY REFERENCES app_user(id) ON DELETE CASCADE,
 version bigint NOT NULL DEFAULT 0 CHECK(version>=0)
);
CREATE TABLE student_mastery (
 student_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
 topic_id uuid NOT NULL REFERENCES topic(id), score numeric(4,3) NOT NULL DEFAULT 0 CHECK(score BETWEEN 0 AND 1),
 attempts_count integer NOT NULL DEFAULT 0 CHECK(attempts_count BETWEEN 0 AND 1000000),
 last_attempt_at timestamptz, version bigint NOT NULL DEFAULT 0,
 PRIMARY KEY(student_id,topic_id)
);
CREATE TABLE assessment_attempt (
 id uuid PRIMARY KEY, student_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
 session_id uuid NOT NULL, exercise_id uuid NOT NULL REFERENCES exercise(id), assignment_id uuid NOT NULL,
 submission_id uuid NOT NULL, answer varchar(256) NOT NULL,
 result varchar(16) NOT NULL CHECK(result IN('correct','incorrect','ambiguous')),
 reason varchar(64) NOT NULL, attempted_at timestamptz NOT NULL,
 FOREIGN KEY(session_id,student_id) REFERENCES teaching_session(id,student_id) ON DELETE CASCADE,
 FOREIGN KEY(assignment_id,session_id,exercise_id) REFERENCES exercise_assignment(id,session_id,exercise_id),
 UNIQUE(student_id,submission_id), UNIQUE(assignment_id)
);
CREATE INDEX attempt_student_time ON assessment_attempt(student_id,attempted_at);
CREATE TABLE mastery_audit (
 attempt_id uuid PRIMARY KEY REFERENCES assessment_attempt(id) ON DELETE CASCADE,
 previous_score numeric(4,3) NOT NULL, new_score numeric(4,3) NOT NULL,
 policy_version varchar(32) NOT NULL CHECK(policy_version='heuristic-v1'),
 calculation jsonb NOT NULL, snapshot_version varchar(64) NOT NULL
);
CREATE TABLE misconception_observation (
 student_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
 topic_id uuid NOT NULL REFERENCES topic(id), exercise_id uuid NOT NULL REFERENCES exercise(id),
 attempt_id uuid NOT NULL REFERENCES assessment_attempt(id) ON DELETE CASCADE,
 code varchar(64) NOT NULL, observed_at timestamptz NOT NULL, evidence jsonb NOT NULL,
 PRIMARY KEY(student_id,code,exercise_id), UNIQUE(attempt_id,code)
);
CREATE TABLE learning_event (
 id uuid PRIMARY KEY, sequence bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
 student_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
 session_id uuid NOT NULL REFERENCES teaching_session(id) ON DELETE CASCADE,
 attempt_id uuid NOT NULL REFERENCES assessment_attempt(id) ON DELETE CASCADE,
 idempotency_key varchar(256) NOT NULL, event_type varchar(64) NOT NULL,
 payload jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 UNIQUE(student_id,idempotency_key)
);
CREATE TABLE turn_submission (
 student_id uuid NOT NULL REFERENCES app_user(id) ON DELETE CASCADE,
 submission_id uuid NOT NULL, session_id uuid NOT NULL REFERENCES teaching_session(id) ON DELETE CASCADE,
 payload_hash char(64) NOT NULL, response jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(student_id,submission_id)
);

INSERT INTO subject VALUES('10000000-0000-0000-0000-000000000001','math','Mathematics');
INSERT INTO topic VALUES
 ('20000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000001','fractions','Fractions',true),
 ('20000000-0000-0000-0000-000000000002','10000000-0000-0000-0000-000000000001','arithmetic','Arithmetic',false),
 ('20000000-0000-0000-0000-000000000003','10000000-0000-0000-0000-000000000001','basic_algebra','Basic algebra',false);
-- Questions/keys/patterns reused verbatim from the existing Python authored bank.
INSERT INTO exercise VALUES
 ('30000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','Calculate 1/2 + 1/3. Give a fraction or an exact expression.','5/6',3,'[{"code":"add_numerators_and_denominators","expression":"2/5"}]','["Find a common denominator before combining the fractions."]'),
 ('30000000-0000-0000-0000-000000000002','20000000-0000-0000-0000-000000000001','Calculate 2/3 + 1/4. Give a fraction or an exact expression.','11/12',4,'[{"code":"add_numerators_and_denominators","expression":"3/7"}]','["Find a common denominator before combining the fractions."]'),
 ('30000000-0000-0000-0000-000000000003','20000000-0000-0000-0000-000000000001','Calculate 1/4 + 1/4.','1/2',2,'[]','["Think about how many equal-sized parts are being combined."]'),
 ('30000000-0000-0000-0000-000000000004','20000000-0000-0000-0000-000000000002','Calculate 2 + 3 * 4.','14',1,'[]','[]'),
 ('30000000-0000-0000-0000-000000000005','20000000-0000-0000-0000-000000000003','Expand 3(x + 4).','3*x+12',4,'[{"code":"partial_distribution","expression":"3*x+4"}]','[]'),
 ('30000000-0000-0000-0000-000000000006','20000000-0000-0000-0000-000000000003','Expand 2(x + 5).','2*x+10',5,'[{"code":"partial_distribution","expression":"2*x+5"}]','[]');
