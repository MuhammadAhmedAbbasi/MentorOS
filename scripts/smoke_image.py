"""Build and exercise the nonroot image over loopback; never call a language model."""

import argparse
import json
import os
import secrets
import socket
import subprocess
import time
from pathlib import Path
from uuid import uuid4

import httpx

from mentoros_ai.adapters.synthetic import synthetic_assessment, synthetic_context, synthetic_turn


def docker(arguments: list[str], *, environment: dict[str, str] | None = None,
           timeout: int = 30) -> str:
    result = subprocess.run(["docker", *arguments], capture_output=True, text=True,
                            timeout=timeout, check=False, env=environment)
    if result.returncode:
        # Docker command arguments can include identifiers, but never token values;
        # caller passes synthetic credentials via process environment only.
        raise RuntimeError(f"Docker {arguments[0]} failed: {result.stderr[-1200:]}")
    return (result.stdout + result.stderr).strip() if arguments[0] == "logs" else result.stdout.strip()


def exercise(base_url: str, token: str) -> None:
    with httpx.Client(base_url=base_url, timeout=10, trust_env=False) as client:
        deadline = time.monotonic() + 30
        while True:
            try:
                response = client.get("/health")
                if response.status_code == 200:
                    break
            except httpx.TransportError:
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError("Image failed liveness within 30 seconds")
            time.sleep(.1)
        assert client.get("/openapi.json").status_code == 401
        headers = {"Authorization": f"Bearer {token}"}
        context = synthetic_context()
        turn = synthetic_turn(context, inline=True).model_dump(mode="json")
        decision = client.post("/internal/v1/tutoring/decide", json=turn, headers=headers)
        decision.raise_for_status()
        assert decision.json()["decision"]["action"] == "explain"
        assert decision.json()["persistence"] == "not_committed"
        generated = client.post("/internal/v1/tutoring/generate", json=turn, headers=headers)
        generated.raise_for_status()
        teaching = generated.json()["teaching_response"]
        assert teaching["fallback_code"] == "authored_safe_content"
        assert teaching["model"] == "authored-fractions-v1"
        assessed = client.post("/internal/v1/assessment/evaluate",
                               json=synthetic_assessment().model_dump(mode="json"), headers=headers)
        assessed.raise_for_status()
        assert assessed.json()["public_result"]["result"] == "incorrect"
        assert "reference_expression" not in assessed.text
        invalid = client.post("/internal/v1/tutoring/decide",
                              json={"student_message": "SYNTHETIC_ERROR_CANARY"}, headers=headers)
        assert invalid.status_code == 422 and "SYNTHETIC_ERROR_CANARY" not in invalid.text


def smoke(image: str, *, build: bool) -> None:
    root = Path(__file__).resolve().parents[1]
    if build:
        docker(["build", "--tag", image, str(root)], timeout=600)
    name = f"mentoros-day12-{uuid4().hex[:12]}"
    invalid_name = name + "-missing-token"
    token = secrets.token_urlsafe(32)
    environment = {**os.environ, "SERVICE_TOKEN": token}
    created: list[str] = []
    try:
        docker(["run", "--detach", "--name", name, "--publish", "127.0.0.1::8000",
                "--env", "SERVICE_TOKEN", "--env", "APP_ENV=test", "--env", "BACKEND_MODE=mock",
                "--env", "TEACHING_MODE=authored", "--env", "OLLAMA_BASE_URL=http://127.0.0.1:1",
                image], environment=environment)
        created.append(name)
        uid = docker(["exec", name, "id", "-u"])
        assert uid != "0", "Image must not run as root"
        binding = docker(["port", name, "8000/tcp"]).splitlines()[0]
        exercise("http://" + binding, token)
        logs = docker(["logs", name])
        assert token not in logs and "SYNTHETIC_ERROR_CANARY" not in logs
        host, port = binding.rsplit(":", 1)
        # Hold an authenticated request body open: exercises real in-flight HTTP
        # cancellation without a model or external dependency.
        stalled = socket.create_connection((host, int(port)), timeout=3)
        try:
            stalled.sendall((
                "POST /internal/v1/tutoring/decide HTTP/1.1\r\nHost: localhost\r\n"
                f"Authorization: Bearer {token}\r\nContent-Length: 4096\r\n"
                "Content-Type: application/json\r\n\r\n{"
            ).encode())
            time.sleep(.2)
            started = time.monotonic()
            docker(["stop", "--time", "10", name], timeout=15)
            shutdown_seconds = round(time.monotonic() - started, 3)
        finally:
            stalled.close()
        assert shutdown_seconds <= 15
        exit_code = docker(["inspect", "--format", "{{.State.ExitCode}}", name])
        assert exit_code != "137", "Image was forcibly killed instead of gracefully stopped"
        logs = docker(["logs", name])
        assert token not in logs and "SYNTHETIC_ERROR_CANARY" not in logs
        docker(["run", "--detach", "--name", invalid_name, "--env", "APP_ENV=test",
                "--env", "BACKEND_MODE=mock", "--env", "TEACHING_MODE=authored", image])
        created.append(invalid_name)
        failure_code = docker(["wait", invalid_name], timeout=20)
        assert failure_code != "0", "Image without SERVICE_TOKEN must fail startup"
        print(json.dumps({"image": image, "uid": uid, "status": "passed",
                          "shutdown_seconds": shutdown_seconds, "shutdown_probe": "incomplete_authenticated_body",
                          "checks": ["liveness", "authentication", "authored teaching", "SymPy",
                                     "sanitized errors/logs", "credential startup failure"]}))
    finally:
        # Remove only the uniquely named containers created by this invocation.
        for owned in created:
            docker(["rm", "--force", owned], timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="mentoros-ai:day12-local")
    parser.add_argument("--skip-build", action="store_true")
    arguments = parser.parse_args()
    smoke(arguments.image, build=not arguments.skip_build)
