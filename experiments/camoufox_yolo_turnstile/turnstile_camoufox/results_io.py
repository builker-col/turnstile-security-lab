"""Metadatos y carpetas por ejecución bajo ``results/runs/``."""

from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from turnstile_camoufox.config import EXPERIMENT_ROOT


def iso_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def make_run_id() -> str:
    return f"{datetime.now(timezone.utc):%Y%m%d_%H%M%S}_{os.getpid()}"


def repo_root() -> Path:
    """Raíz del repositorio ``turnstile-security-lab``."""
    return EXPERIMENT_ROOT.parent.parent


def try_git_commit() -> str | None:
    try:
        r = subprocess.run(
            ["git", "-C", str(repo_root()), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if r.returncode == 0 and (r.stdout or "").strip():
            return (r.stdout or "").strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def write_run_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def finalize_run_json(
    run_dir: Path,
    exit_code: int | None,
    final_url: str | None,
) -> None:
    path = run_dir / "run.json"
    if not path.is_file():
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        data = {}
    data["exit_code"] = 1 if exit_code is None else exit_code
    data["finished_at"] = iso_now()
    if final_url is not None:
        data["final_url"] = final_url
    shots = run_dir / "screenshots"
    if shots.is_dir():
        data["screenshots"] = sorted(
            f.name for f in shots.iterdir() if f.is_file() and f.suffix.lower() == ".png"
        )
    write_run_json(path, data)
