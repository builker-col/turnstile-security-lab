# Resultados del experimento Camoufox

Aquí se escriben las salidas **automáticas** de cada ejecución de `run_experiment.py`.

## Convención

- `runs/<run_id>/` — una carpeta por ejecución (`run_id` suele ser fecha/hora UTC + PID).
- `runs/<run_id>/run.json` — metadatos: cuándo empezó y terminó, argumentos de línea de comandos, flags, código de salida, plataforma, commit git si está disponible, etc. No incluye secretos (`TURNSTILE_SECRET_KEY` no se vuelca).
- `runs/<run_id>/screenshots/` — capturas PNG asociadas a fallos (si las hubo).

El contenido de `runs/` está ignorado en git salvo este README; conserva manualmente las corridas que quieras archivar o compartir.
