"""CLI del experimento Camoufox + Turnstile."""

from __future__ import annotations

import argparse
import asyncio
import os

from turnstile_camoufox.config import DEFAULT_TURNSTILE_IFRAME_WAIT_SEC
from turnstile_camoufox.runner import run


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Experimento Camoufox + YOLO contra el formulario Turnstile del lab (YOLO por defecto).",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Ejecutar sin ventana (por defecto se muestra el navegador).",
    )
    parser.add_argument(
        "--name",
        default="CamoufoxLab",
        help="Valor del campo Nombre (por defecto: CamoufoxLab).",
    )
    parser.add_argument(
        "--token-timeout",
        type=int,
        default=120,
        metavar="SEC",
        help="Segundos máximos esperando el token Turnstile (default: 120).",
    )
    parser.add_argument(
        "--nav-timeout",
        type=int,
        default=45,
        metavar="SEC",
        help="Timeout de navegación / acciones en segundos (default: 45).",
    )
    parser.add_argument(
        "--keep-open",
        action="store_true",
        help=(
            "Si hay error, espera Enter antes de cerrar el navegador "
            "(para inspeccionar Turnstile / consola)."
        ),
    )
    parser.add_argument(
        "--click-turnstile",
        action="store_true",
        help=(
            "Solo heurística DOM sobre el iframe (sin cargar YOLO). "
            "Tras rellenar el nombre, espera (por defecto "
            f"{DEFAULT_TURNSTILE_IFRAME_WAIT_SEC:.0f} s, ver --turnstile-iframe-wait) "
            "y hace varias rondas de clics en el iframe. "
            "Por defecto el experimento usa YOLO+visión (pesos obligatorios; códigos 10/11 si fallan)."
        ),
    )
    parser.add_argument(
        "--yolo-weights",
        default=None,
        metavar="PATH",
        help=(
            "Ruta al archivo .pt (modo YOLO por defecto). "
            "Si omites este flag: TURNSTILE_YOLO_WEIGHTS o models/turnstile_yolo.pt en la carpeta del experimento. "
            "No aplica si pasas --click-turnstile."
        ),
    )
    parser.add_argument(
        "--yolo-conf",
        type=float,
        default=0.4,
        metavar="FLOAT",
        help="Confianza mínima para detecciones YOLO (solo con asistencia YOLO; default: 0.4).",
    )
    parser.add_argument(
        "--turnstile-iframe-wait",
        type=float,
        default=DEFAULT_TURNSTILE_IFRAME_WAIT_SEC,
        metavar="SEC",
        help=(
            "Segundos a esperar antes de la primera ronda de clics asistidos "
            f"(default: {DEFAULT_TURNSTILE_IFRAME_WAIT_SEC:.0f}). Usa 0 para no esperar."
        ),
    )
    args = parser.parse_args()

    base_url = os.environ.get("LAB_BASE_URL", "https://turnstile-lab.builker.com").rstrip("/")
    token_ms = max(1, args.token_timeout) * 1000
    nav_ms = max(1, args.nav_timeout) * 1000
    iframe_wait = max(0.0, float(args.turnstile_iframe_wait))

    use_yolo_assist = not args.click_turnstile

    code = asyncio.run(
        run(
            base_url=base_url,
            name=args.name,
            headless=args.headless,
            token_timeout_ms=token_ms,
            nav_timeout_ms=nav_ms,
            keep_open_on_error=args.keep_open,
            click_turnstile=args.click_turnstile,
            use_yolo_assist=use_yolo_assist,
            yolo_weights=args.yolo_weights,
            yolo_conf=args.yolo_conf,
            turnstile_iframe_wait_sec=iframe_wait,
        )
    )
    raise SystemExit(code)


if __name__ == "__main__":
    main()
