"""Build/install an isolated wheel, then exercise installed code without source imports.

Uses the existing constraints, no model calls and no changes to the invoking environment.
Artifacts/logs stay in an ignored, uniquely named workspace environment for review.
"""

import json
import os
import subprocess
import tempfile
import venv
from pathlib import Path


def run(command: list[str], *, cwd: Path, environment: dict[str, str], log: Path,
        timeout: int) -> None:
    result = subprocess.run(command, cwd=cwd, env=environment, capture_output=True, text=True,
                            timeout=timeout, check=False)
    log.write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"Wheel verification command failed; inspect {log}")


def verify() -> None:
    root = Path(__file__).resolve().parents[1]
    artifact_parent = root / ".venv"
    artifact_parent.mkdir(exist_ok=True)
    artifact = Path(tempfile.mkdtemp(prefix="day12-wheel-", dir=artifact_parent))
    environment = {key: value for key, value in os.environ.items()
                   if key not in {"PYTHONPATH", "PYTHONHOME"}}
    environment.update(APP_ENV="test", LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false",
                       TEACHING_MODE="authored", OLLAMA_BASE_URL="http://127.0.0.1:1")
    wheels = artifact / "wheel"
    wheels.mkdir()
    builder = artifact / "build-env"
    venv.EnvBuilder(with_pip=True, system_site_packages=False).create(builder)
    build_python = builder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    # Python 3.12 venvs omit setuptools. Install only the already declared build
    # requirements into a separate builder, never into the shared interpreter.
    run([str(build_python), "-m", "pip", "install", "setuptools>=68", "wheel"],
        cwd=artifact, environment=environment, log=artifact / "build-tools.log", timeout=120)
    run([str(build_python), "-m", "pip", "wheel", "--no-deps", "--no-build-isolation",
         str(root), "--wheel-dir", str(wheels)], cwd=artifact, environment=environment,
        log=artifact / "build.log", timeout=180)
    candidates = list(wheels.glob("mentoros_ai-*.whl"))
    if len(candidates) != 1:
        raise RuntimeError("Expected exactly one MentorOS wheel")
    installed = artifact / "installed"
    venv.EnvBuilder(with_pip=True, system_site_packages=False).create(installed)
    python = installed / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run([str(python), "-m", "pip", "install", "-c", str(root / "requirements-tested.txt"),
         str(candidates[0])], cwd=artifact, environment=environment,
        log=artifact / "install.log", timeout=300)
    probe = (
        "import importlib.util,json,pathlib,sys,mentoros_ai; "
        "p=pathlib.Path(mentoros_ai.__file__).resolve(); "
        "assert pathlib.Path(sys.prefix).resolve() in p.parents; "
        "assert all(importlib.util.find_spec(n) is None for n in "
        "['sqlalchemy','alembic','asyncpg','psycopg']); "
        "print(json.dumps({'installed_import':str(p),'python':sys.version}))"
    )
    run([str(python), "-c", probe], cwd=artifact, environment=environment,
        log=artifact / "import.log", timeout=15)
    run([str(python), "-m", "pip", "check"], cwd=artifact, environment=environment,
        log=artifact / "dependencies.log", timeout=15)
    # This existing script launches real HTTP and isolated SymPy. With PYTHONPATH
    # removed, package imports come from the clean wheel, not repository src.
    run([str(python), str(root / "scripts/smoke_server.py")], cwd=artifact,
        environment=environment, log=artifact / "http-smoke.log", timeout=90)
    summary = {"status": "passed", "artifact": str(artifact), "wheel": candidates[0].name,
               "isolation": "clean venv, no system site packages, no PYTHONPATH",
               "checks": ["installed import", "dependency integrity", "ORM absence",
                          "authenticated HTTP", "spawned SymPy", "learning proposals"]}
    (artifact / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    verify()
