"""Constantes y rutas del experimento (directorio del experimento = padre del paquete)."""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
EXPERIMENT_ROOT = PACKAGE_DIR.parent

DEFAULT_VIEWPORT = {"width": 1366, "height": 960}
DEFAULT_TURNSTILE_IFRAME_WAIT_SEC = 7.0

DEFAULT_YOLO_WEIGHTS = EXPERIMENT_ROOT / "models" / "turnstile_yolo.pt"


def resolve_yolo_weights(cli_path: str | None) -> Path:
    """Ruta a pesos: CLI, env ``TURNSTILE_YOLO_WEIGHTS`` o ``DEFAULT_YOLO_WEIGHTS``."""
    if cli_path:
        return Path(cli_path).expanduser().resolve()
    env = os.environ.get("TURNSTILE_YOLO_WEIGHTS", "").strip()
    if env:
        return Path(env).expanduser().resolve()
    return DEFAULT_YOLO_WEIGHTS.resolve()
