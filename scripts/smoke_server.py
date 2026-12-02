"""Start a real Uvicorn subprocess and exercise internal APIs over loopback HTTP."""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from pydantic import SecretStr

from mentoros_ai.adapters.mock_backend import InMemoryContextLoader
from mentoros_ai.adapters.synthetic import DEMO_TOKEN, synthetic_context, synthetic_turn
from mentoros_ai.core.config import Settings
from mentoros_ai.main import create_app


def smoke() -> None:
    root = Path(__file__).resolve().parents[1]
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    environment = {
        **os.environ, "SERVICE_TOKEN": DEMO_TOKEN, "APP_ENV": "test", "BACKEND_MODE": "mock",
        "DATABASE_URL": "unused", "OLLAMA_BASE_URL": "http://127.0.0.1:1",
        "LLM_TIMEOUT_SECONDS": "1", "LLM_MAX_RETRIES": "0",
        "LANGSMITH_TRACING": "false", "LANGCHAIN_TRACING_V2": "false",
    }
    process = subprocess.Popen([
        sys.executable, "-m", "uvicorn", "mentoros_ai.main:app", "--host", "127.0.0.1",
        "--port", str(port), "--no-access-log",
    ], cwd=root, env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=10, trust_env=False,
                          headers={"Authorization": f"Bearer {DEMO_TOKEN}"}) as client:
            deadline = time.monotonic() + 15
            while True:
                if process.poll() is not None:
                    raise RuntimeError("AI server exited before health check")
                try:
                    client.get("/health").raise_for_status()
                    break
                except httpx.TransportError:
                    if time.monotonic() >= deadline:
                        raise RuntimeError("AI server failed to become healthy") from None
                    time.sleep(0.05)
            routes = {
                "tutoring": "/internal/v1/tutoring/decide",
                "assessment": "/internal/v1/assessment/evaluate",
                "mastery": "/internal/v1/mastery/calculate",
                "misconceptions-2": "/internal/v1/misconceptions/analyze",
                "adaptive-answer": "/internal/v1/tutoring/adapt",
            }
            results = {}
            for name, route in routes.items():
                payload = json.loads((root / "docs/examples" / f"{name}-request.json").read_text())
                response = client.post(route, json=payload)
                response.raise_for_status()
                results[name] = response.json()
                assert results[name]["persistence"] == "not_committed"
            assert results["tutoring"]["decision"]["action"] == "explain"
            assert results["assessment"]["public_result"]["result"] == "incorrect"
            assert results["mastery"]["calculation"]["new_score"] == "0.220"
            assert results["misconceptions-2"]["hypotheses"][0]["confirmed"]
            assert results["adaptive-answer"]["mastery_proposal"]["calculation"]["new_score"] == "0.220"
            assert results["adaptive-answer"]["next_action"]["assignment_status"] == "recommendation_only"
        # The default mock fixture store is intentionally empty. Run a second in-process
        # HTTP app with an explicit synthetic fixture to exercise generation failure.
        settings = Settings(service_token=SecretStr(DEMO_TOKEN), backend_mode="mock",
                            ollama_base_url="http://127.0.0.1:1", llm_timeout_seconds=1,
                            llm_max_retries=0)
        app = create_app(settings, loader=InMemoryContextLoader([synthetic_context()]))
        with TestClient(app, base_url="http://synthetic.invalid") as synthetic_client:
            generation = synthetic_client.post(
                "/internal/v1/tutoring/generate", json=synthetic_turn().model_dump(mode="json"),
                headers={"Authorization": f"Bearer {environment['SERVICE_TOKEN']}"},
            )
            generation.raise_for_status()
            assert generation.json()["teaching_response"]["generation_status"] == "fallback"
        print("Live HTTP smoke passed: health, decision, generation fallback, SymPy, mastery and confirmation")
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


if __name__ == "__main__":
    smoke()
