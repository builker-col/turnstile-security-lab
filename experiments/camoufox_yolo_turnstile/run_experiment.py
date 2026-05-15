"""
Punto de entrada del experimento Camoufox + YOLO + Turnstile.

La implementación vive en el paquete ``turnstile_camoufox/``. Ejecuta::

    python run_experiment.py --help

Prerrequisitos, ejemplos y códigos de salida: ver ``README.md`` en esta carpeta.
"""

from __future__ import annotations

from turnstile_camoufox.cli import main

if __name__ == "__main__":
    main()
