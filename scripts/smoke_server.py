"""Start a real Uvicorn subprocess and exercise internal APIs over loopback HTTP."""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

from mentoros_ai.adapters.synthetic import DEMO_TOKEN


def smoke() -> None:
    root = Path(__file__).resolve().parents[1]
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    environment = {
        **os.environ, "SERVICE_TOKEN": DEMO_TOKEN, "APP_ENV": "test", "BACKEND_MODE": "mock",
        "DATABASE_URL": "unused", "OLLAMA_BASE_URL": "http://127.0.0.1:1",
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
            assert client.post("/internal/v1/tutoring/generate").status_code == 501
        print("Live HTTP smoke passed: health, tutoring, real SymPy, mastery, confirmation, Day 9 unavailable")
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


if __name__ == "__main__":
    smoke()
