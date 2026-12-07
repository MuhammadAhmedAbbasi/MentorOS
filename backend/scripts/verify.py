"""Real PostgreSQL/Maven/image verification using Docker and Python's standard library.

Creates only uniquely named local resources and removes them in finally. No model calls.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import subprocess
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from integrity_smoke import verify_integrity
from learning_smoke import verify_learning

ROOT = Path(__file__).resolve().parents[2]
MAVEN = "maven:3.9.9-eclipse-temurin-21@sha256:3a4ab3276a087bf276f79cae96b1af04f53731bec53fb2e651aca79e4b10211e"
POSTGRES = "postgres:16-alpine@sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d"


def run(*args: str, timeout: int = 600, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(args, check=False, cwd=ROOT, env=env, capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"Command failed ({result.returncode}): {args[0:3]}\n"
                           + result.stdout[-12000:] + result.stderr[-4000:])
    return (result.stdout + result.stderr).strip()


def request(base: str, path: str, method: str = "GET", body: dict | None = None,
            token: str | None = None) -> tuple[int, dict]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as error:
        raw = error.read()
        return error.code, json.loads(raw) if raw else {}


def wait_ready(base: str, seconds: int = 90) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if request(base, "/ready")[0] == 200:
                return
        except (OSError, TimeoutError):
            pass
        time.sleep(1)
    raise RuntimeError("Backend did not become ready within its 90s budget")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-image", action="store_true", help="Run Maven integration tests only")
    parser.add_argument("--export", action="store_true", help="Write generated public OpenAPI")
    args = parser.parse_args()
    started = time.monotonic()
    suffix = secrets.token_hex(4)
    network, database = f"mentoros-d13-{suffix}", f"mentoros-d13-db-{suffix}"
    builder, app = f"mentoros-d13-build-{suffix}", f"mentoros-d13-app-{suffix}"
    ai = f"mentoros-d13-ai-{suffix}"
    env = os.environ.copy()
    env.update(POSTGRES_PASSWORD=secrets.token_urlsafe(32), DATABASE_USERNAME="mentoros",
               DATABASE_URL=f"jdbc:postgresql://{database}:5432/mentoros",
               AUTH_REQUESTS_PER_MINUTE="100", OPENAPI_ENABLED="true")
    env.update(SERVICE_TOKEN=secrets.token_urlsafe(32), AI_BASE_URL=f"http://{ai}:8000")
    env["AI_SERVICE_TOKEN"] = env["SERVICE_TOKEN"]
    env["DATABASE_PASSWORD"] = env["POSTGRES_PASSWORD"]
    cache = ROOT / ".venv" / "day13-m2"
    cache.mkdir(parents=True, exist_ok=True)
    # Maven runs as root in Docker. Pre-create the bind-mounted output directory
    # as the host user so later host-side schema export remains writable on Linux.
    (ROOT / "backend" / "target").mkdir(parents=True, exist_ok=True)
    created_network = False
    compose_project: str | None = None
    try:
        run("docker", "network", "create", network, timeout=30)
        created_network = True
        run("docker", "run", "-d", "--name", database, "--network", network,
            "-e", "POSTGRES_PASSWORD", "-e", "POSTGRES_USER=mentoros", "-e", "POSTGRES_DB=mentoros",
            POSTGRES, env=env, timeout=90)
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            check = subprocess.run(["docker", "exec", database, "pg_isready", "-U", "mentoros"],
                                   check=False, capture_output=True, timeout=5)
            if check.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("PostgreSQL did not become ready within45s")
        print("Empty PostgreSQL ready; running real HTTP/JDBC integration tests", flush=True)
        output = run("docker", "run", "--rm", "--name", builder, "--network", network,
                     "--mount", f"type=bind,source={ROOT / 'backend'},target=/workspace",
                     "--mount", f"type=bind,source={cache},target=/root/.m2", "-w", "/workspace",
                     "-e", "DATABASE_URL", "-e", "DATABASE_USERNAME", "-e", "DATABASE_PASSWORD",
                     "-e", "AUTH_REQUESTS_PER_MINUTE", MAVEN, "mvn", "-B", "--no-transfer-progress",
                     "verify", env=env, timeout=600)
        print(output[-7000:], flush=True)
        if args.skip_image:
            return
        print("Building nonroot Java image", flush=True)
        run("docker", "build", "-t", "mentoros-backend:day13-local", "backend", timeout=600)
        run("docker", "build", "-t", "mentoros-ai:day14-local", ".", timeout=600)
        run("docker", "run", "-d", "--name", ai, "--network", network,
            "-e", "SERVICE_TOKEN", "-e", "APP_ENV=development", "-e", "BACKEND_MODE=mock",
            "-e", "TEACHING_MODE=authored", "-e", "LANGSMITH_TRACING=false",
            "-e", "LANGCHAIN_TRACING_V2=false", "-e", "LANGCHAIN_TRACING=false",
            "mentoros-ai:day14-local", env=env, timeout=30)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if run("docker", "inspect", "--format", "{{.State.Health.Status}}", ai, timeout=15) == "healthy":
                break
            time.sleep(1)
        else:
            raise RuntimeError("Python AI image did not pass its health check within60s")
        run("docker", "run", "-d", "--name", app, "--network", network,
            "-p", "127.0.0.1::8000", "-e", "DATABASE_URL", "-e", "DATABASE_USERNAME",
            "-e", "DATABASE_PASSWORD", "-e", "OPENAPI_ENABLED", "-e", "AUTH_REQUESTS_PER_MINUTE=100",
            "-e", "AI_BASE_URL", "-e", "AI_SERVICE_TOKEN",
            "mentoros-backend:day13-local", env=env, timeout=30)
        port = run("docker", "port", app, "8000/tcp", timeout=10).rsplit(":", 1)[1]
        base = f"http://127.0.0.1:{port}"
        wait_ready(base)
        uid = run("docker", "exec", app, "id", "-u", timeout=10)
        if uid == "0":
            raise AssertionError("Backend image must run nonroot")
        email, password = f"restart-{suffix}@example.test", "SyntheticRestartPassword42!"
        status, auth = request(base, "/api/v1/auth/register", "POST", {"email": email, "password": password})
        assert status == 201, (status, "registration failed")
        token = auth["accessToken"]
        status, profile = request(base, "/api/v1/students/me", "PATCH",
                                  {"learningGoals": "Persist synthetic profile across restart"}, token)
        assert status == 200
        samples: dict = {}
        learning = verify_learning(base, request, samples)
        def sql(statement: str) -> str:
            return run("docker", "exec", database, "psql", "-U", "mentoros", "-d", "mentoros",
                       "-At", "-v", "ON_ERROR_STOP=1", "-c", statement, timeout=15)
        verify_integrity(base, request, sql)
        before = time.monotonic()
        run("docker", "restart", "--time", "15", app, timeout=30)
        # Docker Desktop may allocate a new ephemeral host port on container restart.
        port = run("docker", "port", app, "8000/tcp", timeout=10).rsplit(":", 1)[1]
        base = f"http://127.0.0.1:{port}"
        wait_ready(base)
        status, restored = request(base, "/api/v1/students/me", token=token)
        assert status == 200 and restored == profile, "Restart lost profile/session persistence"
        status, history = request(base, f"/api/v1/teaching/sessions/{learning['sessionId']}/messages?limit=50",
                                  token=learning["token"])
        assert status == 200 and len(history["items"]) == learning["historyCount"]
        assert request(base, "/api/v1/progress/me", token=learning["token"])[1]["totalAttempts"] == learning["totalAttempts"]
        active_path = f"/api/v1/teaching/sessions/{learning['activeSessionId']}/messages"
        status, remembered = request(base, active_path, "POST", {
            "submissionId": str(uuid.uuid4()), "expectedVersion": learning["activeVersion"],
            "message": "Help me understand fractions again"}, learning["token"])
        assert status == 200 and remembered["messages"][1]["teaching"]["kind"] == "worked_example"
        learning["activeVersion"] = remembered["version"]
        remembered_history = request(base, active_path, token=learning["token"])[1]["items"]
        print(f"Nonroot UID={uid}; restart and repeat Flyway validation/persistence passed "
              f"in {time.monotonic() - before:.2f}s", flush=True)
        run("docker", "stop", ai, timeout=30)
        outage_path = f"/api/v1/teaching/sessions/{learning['activeSessionId']}/messages"
        status, failure = request(base, outage_path, "POST", {
            "submissionId": str(uuid.uuid4()), "expectedVersion": learning["activeVersion"],
            "message": "Explain fractions during outage"}, learning["token"])
        assert status in {503, 504}, (status, failure)
        assert request(base, f"/api/v1/teaching/sessions/{learning['activeSessionId']}",
                       token=learning["token"])[1]["version"] == learning["activeVersion"]
        assert request(base, outage_path, token=learning["token"])[1]["items"] == remembered_history
        print("Real Java-Python teaching/assessment/history/restart and outage rollback passed", flush=True)
        status, specification = request(base, "/v3/api-docs")
        assert status == 200
        specification.pop("servers", None)  # Ephemeral smoke port is not a frontend base URL.
        sample_path = ROOT / "backend/target/public-contract-samples.json"
        sample_path.write_text(json.dumps(samples, indent=2) + "\n", encoding="utf-8")
        (ROOT / "backend/target/public-contract-candidate.json").write_text(
            json.dumps(specification, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        for parent, field in (("SessionView", "activeAssignment"), ("MessageView", "teaching"),
                              ("TurnResult", "assessment"), ("TurnResult", "progress")):
            nullable = specification["components"]["schemas"][parent]["properties"][field]
            assert "anyOf" in nullable and {"type": "null"} in nullable["anyOf"], (parent, field)
        serialized = json.dumps(specification, indent=2, sort_keys=True) + "\n"
        destination = ROOT / "docs" / "backend-openapi.json"
        if args.export:
            destination.write_text(serialized, encoding="utf-8")
            print("Exported docs/backend-openapi.json from actual running application", flush=True)
        else:
            assert destination.read_text(encoding="utf-8") == serialized, "Public OpenAPI drift"
        run("docker", "stop", database, timeout=30)
        assert request(base, "/health")[0] == 200
        assert request(base, "/ready")[0] == 503
        status, outage = request(base, "/api/v1/students/me", token=token)
        assert status == 503 and outage["error"]["code"] == "database_unavailable"
        assert outage["error"]["requestId"]
        print("Database outage: liveness200, readiness503; no fabricated readiness", flush=True)
        logs = run("docker", "logs", app, timeout=10)
        assert not any(secret in logs for secret in (env["DATABASE_PASSWORD"], password, token,
                                                     env["SERVICE_TOKEN"], learning["token"]))
        # Test the documented root Compose definition in its own project/volume, never user data.
        compose_project = f"mentoros-d13-compose-{suffix}"
        env["BACKEND_PORT"] = "0"
        env["OPENAPI_ENABLED"] = "false"
        empty_env = ROOT / ".venv" / "day13-empty.env"
        empty_env.write_text("", encoding="utf-8")
        compose = ("docker", "compose", "--env-file", str(empty_env), "--project-name", compose_project)
        run(*compose, "config", "--quiet", env=env, timeout=20)
        run(*compose, "up", "--build", "-d", "db", "backend", env=env, timeout=600)
        compose_port = run(*compose, "port", "backend", "8000", env=env, timeout=15).rsplit(":", 1)[1]
        compose_base = f"http://127.0.0.1:{compose_port}"
        wait_ready(compose_base)
        db_id = run(*compose, "ps", "-q", "db", env=env, timeout=15)
        bindings = json.loads(run("docker", "inspect", "--format", "{{json .HostConfig.PortBindings}}",
                                  db_id, timeout=10))
        assert not bindings, "PostgreSQL must have no published port"
        assert request(compose_base, "/v3/api-docs")[0] == 404
        assert request(compose_base, "/api/v1/auth/register", "POST",
                       {"email": f"compose-{suffix}@example.test", "password": password})[0] == 201
        verify_learning(compose_base, request)
        print("Actual Compose startup, empty-volume migration, auth and private DB passed", flush=True)
        print(f"Backend verification passed in {time.monotonic() - started:.2f}s", flush=True)
    except Exception:
        # AI logs are allowlisted JSON; print only bounded status metadata for diagnosis.
        try:
            logs = run("docker", "logs", ai, timeout=10)
            statuses = []
            for line in logs.splitlines():
                try:
                    entry = json.loads(line)
                    if isinstance(entry, dict) and entry.get("message") == "request_complete":
                        statuses.append(entry.get("status"))
                except ValueError:
                    pass
            print(f"AI diagnostic HTTP status sequence: {statuses[-20:]}", flush=True)
        except RuntimeError:
            pass
        raise
    finally:
        if compose_project:
            cleanup = subprocess.run(
                ["docker", "compose", "--env-file", str(ROOT / ".venv" / "day13-empty.env"),
                 "--project-name", compose_project, "down", "--volumes", "--rmi", "local"],
                cwd=ROOT, env=env, check=False, capture_output=True, timeout=60)
            if cleanup.returncode:
                print(f"Cleanup failed for owned Compose project {compose_project}", flush=True)
        for owned in (builder, app, ai, database):
            subprocess.run(["docker", "rm", "-f", "-v", owned], check=False,
                           capture_output=True, timeout=30)
        if created_network:
            run("docker", "network", "rm", network, timeout=30)
        # Removal may legitimately report "no such container" for an unstarted resource.
        # Verify actual absence so a failed removal can never be mistaken for cleanup.
        for resource in ("container", "network", "volume"):
            flags = ("--all", "--quiet") if resource == "container" else ("--quiet",)
            remaining = run("docker", resource, "ls", *flags,
                            "--filter", f"name=mentoros-d13-.*{suffix}", timeout=15)
            if remaining:
                raise RuntimeError(f"Owned {resource} cleanup incomplete for suffix {suffix}")
        print("Owned Docker resources cleaned and absence verified", flush=True)


if __name__ == "__main__":
    main()
