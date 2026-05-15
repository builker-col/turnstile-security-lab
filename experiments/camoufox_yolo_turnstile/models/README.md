# Pesos YOLO

Coloca aquí el archivo **`turnstile_yolo.pt`** (entrenado para las clases del widget Turnstile que usa el experimento).

Los archivos `*.pt` en esta carpeta están en `.gitignore` (suelen ser muy grandes). No subas pesos al repositorio sin criterio (LFS u otro mecanismo).

Ruta por defecto que resuelve el script: `models/turnstile_yolo.pt` relativa a la raíz del experimento. Puedes sobreescribir con `--yolo-weights` o la variable de entorno `TURNSTILE_YOLO_WEIGHTS`.
