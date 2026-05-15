# Turnstile security lab

Repositorio de laboratorio para probar **Cloudflare Turnstile** en un entorno controlado: aplicación web en Next.js y scripts de experimentación en Python.

## Contenido

| Ruta | Descripción |
|------|-------------|
| [`app/`](app/) | Aplicación Next.js con formulario Turnstile y verificación en servidor. |
| [`experiments/camoufox_yolo_turnstile/`](experiments/camoufox_yolo_turnstile/) | Experimento **Camoufox** + **YOLO** + Playwright; por defecto exige `models/turnstile_yolo.pt` y dependencias; `--click-turnstile` = solo DOM sin modelo. Guía en su [README](experiments/camoufox_yolo_turnstile/README.md). |
| [`experiments/capsolver_turnstile/`](experiments/capsolver_turnstile/) | Otro experimento (servicios externos); ver su carpeta si aplica. |

## Requisitos rápidos

- **Node.js** (para `app/`): `npm install` y `npm run dev` dentro de `app/`.
- **Python 3.10+** (para experimentos): entorno virtual recomendado; ver el README del experimento concreto.

## Uso responsable

Úsalo solo en **entornos y dominios donde tengas permiso explícito** (p. ej. este lab o tu propio despliegue). No automatizar sitios de terceros sin autorización.
