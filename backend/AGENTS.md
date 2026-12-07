# Java product backend

Scope is Day 14 core backend and existing Python internal API integration. Java 21, Spring Boot 3.5, Maven 3.9,
Spring JDBC, PostgreSQL 16 and Flyway. Preserve root Python AI package/policies and
frozen evidence. Do not implement frontend until backend checkpoint review and separate UI prompt.

Controllers validate/serialize; auth/profile services own workflows and parameterized
JDBC access. Security/config/common packages own bearer boundaries and safe errors.
Use UUID principal identity, never client IDs. No ORM is added to the Python runtime.
Public schema is ../docs/backend-openapi.json; existing ../docs/openapi.json is internal AI.

From root: `.\.venv\Scripts\python.exe backend/scripts/verify.py` creates isolated
Docker PostgreSQL/Maven/image resources and cleans them. Use `--export` only for
intentional reviewed contract updates. Native `mvn -B --no-transfer-progress verify`
requires JDK21/Maven and a dedicated test PostgreSQL URL/user/password. Never point
tests at existing application data. Run `git diff --check`; review all untracked Java
files as well as tracked diffs. Follow root guidance for bounded independent review.

Do not log credentials, tokens, profile payloads or DB exception details. No git
publishing, production deployment, model call or next milestone is implied by this file.
