# Experimento Camoufox + YOLO + Turnstile

Automatiza el formulario del lab con **Camoufox** (Firefox anti-detección) y **Playwright**. **Por defecto** el script usa **YOLO** (captura del viewport + inferencia + fallback DOM): hace falta `models/turnstile_yolo.pt` (o `--yolo-weights` / `TURNSTILE_YOLO_WEIGHTS`) y las dependencias de `requirements.txt`; si faltan pesos o no carga el modelo, termina con **10** u **11** **antes** de abrir el navegador. Con **`--click-turnstile`** solo se usa la heurística DOM sobre el iframe **sin** cargar YOLO.

## Arquitectura y diagramas

### Vista de sistema

El script actúa como **cliente automatizado** frente a la app Next.js del lab: carga la página, rellena el nombre, asiste con Turnstile (por defecto YOLO+visión, o solo DOM con `--click-turnstile`), espera el token en el campo oculto `cf-turnstile-response`, envía el formulario y comprueba la redirección a `/exito`.

```mermaid
flowchart LR
  subgraph client [Cliente_Python]
    shim[run_experiment.py]
    pkg[turnstile_camoufox]
  end
  subgraph browser [Camoufox_Playwright]
    ctx[BrowserContext]
    pg[Page]
  end
  subgraph server [Lab_Next]
    web[App_y_API_Turnstile]
  end
  shim --> pkg
  pkg --> ctx
  ctx --> pg
  pg -->|"HTTP"| web
```

### Flujo principal del script

Orden lógico alineado con `turnstile_camoufox.runner.run`: validación de URL; si **asistencia YOLO** (por defecto), **validación YOLO** (pesos + carga del modelo; códigos 10/11 si falla, sin carpeta `results/`); creación de `results/runs/<id>/`, navegador, flujo de página y `finalize_run_json` al salir.

```mermaid
flowchart TB
  startNode([Inicio])
  validateUrl{URL_valida}
  assistMode{yolo_assist}
  yoloLoad[Cargar_YOLO]
  prepRun[Crear_results_runs_id_y_run_json]
  openBrowser[AsyncCamoufox_y_new_context]
  goto[goto_base_url]
  nameField[Esperar_y_rellenar_Nombre]
  assist[Rama_asistencia_DOM_o_YOLO]
  waitToken[wait_for_function_token]
  submit[Enviar_formulario]
  waitExito[wait_for_url_exito]
  checkBody[Texto_no_eres_un_bot]
  writeEnd[finalize_run_json]
  endOk([exit_0])
  exitEarly[Salida_2_10_11_sin_run_dir]
  exitRun[Salida_error_tras_crear_run]
  startNode --> validateUrl
  validateUrl -->|no| exitEarly
  validateUrl -->|si| assistMode
  assistMode -->|si| yoloLoad
  assistMode -->|no| prepRun
  yoloLoad -->|10_u_11| exitEarly
  yoloLoad -->|ok| prepRun
  prepRun --> openBrowser
  openBrowser --> goto
  goto --> nameField
  nameField --> assist
  assist --> waitToken
  waitToken --> submit
  submit --> waitExito
  waitExito --> checkBody
  checkBody -->|ok| endOk
  checkBody -->|fallo| exitRun
  endOk --> writeEnd
  exitRun --> writeEnd
```

El diagrama resume el final feliz y un fallo en la comprobación del cuerpo; en la práctica, cualquier `return` con código distinto de 0 **después** de `prepRun` ejecuta `finalize_run_json` en el `finally` de `runner.run` (p. ej. timeouts en `goto`, token, envío o URL de `/exito`).

Si `LAB_BASE_URL` es inválida (**código 2**), o si en modo YOLO por defecto fallan los prerequisitos (**10** sin archivo de pesos, **11** sin dependencias o modelo ilegible), el proceso termina **antes** de crear `results/runs/...` (nodo `exitEarly`; no hay `finalize_run_json`). El resto de salidas escribe o actualiza `run.json` en el directorio del run.

### Rama de asistencia Turnstile

Solo una rama de asistencia por ejecución: **YOLO por defecto**; `--click-turnstile` sustituye por solo DOM (sin modelo).

```mermaid
flowchart TB
  afterName[Tras_rellenar_nombre]
  domOnly{click_turnstile}
  yoloFlow[YOLO_y_fallback_DOM]
  domFlow[Heuristica_iframe_varios_puntos]
  waitTok[Esperar_token]
  afterName --> domOnly
  domOnly -->|si| domFlow
  domOnly -->|no| yoloFlow
  yoloFlow --> waitTok
  domFlow --> waitTok
```

### Pipeline YOLO (por defecto)

Con asistencia YOLO el proceso **no arranca** el navegador hasta tener un archivo de pesos válido y un `YoloTurnstileDetector` cargado. En cada ronda de asistencia, la captura del viewport se decodifica a RGB, se infiere con Ultralytics y las coordenadas en imagen se mapean a **píxeles CSS de página** antes de `mouse.click`. Se fuerza `device_scale_factor=1` para alinear captura y viewport.

```mermaid
flowchart LR
  shot[page_screenshot_PNG]
  dec[decode_screenshot_png]
  yolo[YoloTurnstileDetector_suggest]
  map[image_xy_to_page_xy]
  clk[mouse_click]
  shot --> dec --> yolo --> map --> clk
```

**Política de clases** (en `turnstile_camoufox/vision.py`): prioridad `target_checkbox` → `widget_container`; `success_mark` no fuerza clic en checkbox (fallback DOM si aplica).

## Stack técnico

| Capa | Tecnología | Notas |
|------|--------------|--------|
| Navegador embebido | Camoufox | Firefox endurecido; requiere `camoufox fetch`. |
| Automatización | Playwright (vía Camoufox) | Contexto con `viewport` fijo; visión usa `device_scale_factor=1`. |
| Lenguaje | Python 3.10+ | `asyncio` + API async de Playwright. |
| Asistencia YOLO (por defecto) | Ultralytics YOLO, OpenCV, NumPy | Incluidos en `requirements.txt`; obligatorios salvo que uses `--click-turnstile`. |
| Destino | Lab Next.js | Turnstile en iframe cross-origin; el token llega al padre en `input[name="cf-turnstile-response"]`. |

## Estructura de archivos

| Archivo / carpeta | Rol |
|-------------------|-----|
| `run_experiment.py` | Entrada fina: delega en `turnstile_camoufox.cli:main`. |
| `turnstile_camoufox/` | Paquete Python del experimento. |
| `turnstile_camoufox/cli.py` | `argparse` y `asyncio.run(run(...))`. |
| `turnstile_camoufox/runner.py` | Validación YOLO si aplica, orquestación Camoufox, `run.json` / capturas. |
| `turnstile_camoufox/assist.py` | Clics DOM y asistencia YOLO+visión (fallback iframe). |
| `turnstile_camoufox/vision.py` | PNG→RGB, mapeo coordenadas, `YoloTurnstileDetector`. |
| `turnstile_camoufox/config.py` | `EXPERIMENT_ROOT`, viewport, `DEFAULT_YOLO_WEIGHTS`, `resolve_yolo_weights`. |
| `turnstile_camoufox/results_io.py` | IDs de run, `run.json`, `git_commit`. |
| `requirements.txt` | Camoufox + stack YOLO/OpenCV/NumPy (instalación única recomendada). |
| `models/README.md` | Dónde colocar `turnstile_yolo.pt` (el `.pt` no se versiona). |
| `models/turnstile_yolo.pt` | Pesos YOLO por defecto (**obligatorios** salvo `--click-turnstile`; ver `.gitignore`). |
| `results/` | Salidas generadas por ejecución (ver `results/README.md`). |

## Reproducibilidad (paso a paso)

1. **Clonar** el repo y entrar en esta carpeta:

   ```bash
   cd experiments/camoufox_yolo_turnstile
   ```

2. **Entorno virtual** (recomendado):

   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   # Linux/macOS: source .venv/bin/activate
   ```

3. **Instalar dependencias** (Camoufox + YOLO/OpenCV/NumPy en un solo archivo):

   ```bash
   pip install -r requirements.txt
   ```

4. **Binario Camoufox** (una vez por máquina):

   ```bash
   camoufox fetch
   # o: python -m camoufox fetch
   ```

5. **App Next** en otra terminal (desde la raíz del repo o `app/`):

   ```bash
   cd app
   npm install
   npm run dev
   ```

6. **Claves Turnstile** en `app/.env.local`:

   ```env
   NEXT_PUBLIC_TURNSTILE_SITE_KEY=...
   TURNSTILE_SECRET_KEY=...
   ```

7. **URL del lab** (opcional): variable `LAB_BASE_URL` (por defecto el script usa la URL pública del lab si no la defines; para local suele ser `http://localhost:3000`).

8. **Pesos YOLO** (`models/turnstile_yolo.pt`): **obligatorios** en el modo por defecto (colócalos según `models/README.md` o usa `--yolo-weights` / `TURNSTILE_YOLO_WEIGHTS`). Sin archivo resuelto el proceso termina con **10** sin abrir el navegador. Para probar sin modelo, ejecuta con **`--click-turnstile`**.

## Variables de entorno

| Variable | Uso |
|----------|-----|
| `LAB_BASE_URL` | URL base del formulario (sin barra final recomendable). Si es inválida, el proceso termina con código **2** y **no** se crea carpeta bajo `results/runs/`. |
| `TURNSTILE_YOLO_WEIGHTS` | Ruta al `.pt` si no pasas `--yolo-weights` (en modo YOLO por defecto; si no hay `models/turnstile_yolo.pt`, define esta variable o usa `--click-turnstile` para solo DOM). |

No se escriben secretos de Turnstile en `run.json`; solo la URL base pública del lab.

## Opciones de línea de comandos

| Flag | Tipo / default | Descripción breve |
|------|----------------|-------------------|
| `--headless` | flag | Navegador sin ventana. |
| `--name` | str, `CamoufoxLab` | Valor del campo Nombre. |
| `--token-timeout` | int s, `120` | Máximo esperando token en `cf-turnstile-response`. |
| `--nav-timeout` | int s, `45` | Timeouts de navegación y acciones puntuales. |
| `--keep-open` | flag | Tras error, espera Enter antes de cerrar el navegador. |
| `--click-turnstile` | flag | Solo heurística DOM sobre el iframe; **no** carga YOLO ni exige `models/turnstile_yolo.pt`. |
| `--yolo-weights` | path | Modo por defecto: ruta al `.pt`; si omites, `TURNSTILE_YOLO_WEIGHTS` o `models/turnstile_yolo.pt`. Ignorado con `--click-turnstile`. |
| `--yolo-conf` | float, `0.4` | Umbral mínimo de confianza YOLO (solo con asistencia YOLO). |
| `--turnstile-iframe-wait` | float | Segundos antes de la primera ronda de asistencia; `0` desactiva. Default: `DEFAULT_TURNSTILE_IFRAME_WAIT_SEC` en código. |

## Comandos de ejemplo

```bash
python run_experiment.py
python run_experiment.py --headless
LAB_BASE_URL=http://127.0.0.1:3000 python run_experiment.py --token-timeout 180
python run_experiment.py --keep-open
python run_experiment.py --click-turnstile
python run_experiment.py --yolo-weights path/al/modelo.pt
python run_experiment.py --turnstile-iframe-wait 0
```

- Con asistencia YOLO (por defecto) o con `--click-turnstile`, antes de la primera ronda de asistencia se espera un tiempo configurable (`--turnstile-iframe-wait`; el valor por defecto está en `DEFAULT_TURNSTILE_IFRAME_WAIT_SEC` en `turnstile_camoufox/config.py`).
- Con asistencia YOLO se fuerza `device_scale_factor=1` en el contexto del navegador para alinear captura y viewport.

## Resultados de cada ejecución

Cada run crea una carpeta bajo `results/runs/<id>/` con:

- `run.json`: metadatos para reproducir (argv, fechas, flags, código de salida, URL del lab sin secretos, plataforma, `git_commit` si existe, lista de PNG, etc.).
- `screenshots/`: PNG solo si el script guarda captura en un fallo.

Estructura típica:

```text
results/
  README.md
  runs/
    20260115_143022_12345/
      run.json
      screenshots/
        fail-no-token.png
```

### Campos relevantes de `run.json`

| Campo | Descripción |
|-------|-------------|
| `run_id` | Nombre de carpeta del run. |
| `started_at` / `finished_at` | ISO 8601 (UTC). |
| `argv` | Línea de comandos reproducible. |
| `exit_code` | Código de salida del proceso. |
| `lab_base_url` | URL usada (sin secretos). |
| `python_version`, `python_full`, `platform` | Entorno de ejecución. |
| `git_commit` | Hash si el repo es un clon git accesible. |
| `yolo_assist` | `true` si se usa YOLO (por defecto); `false` con `--click-turnstile`. |
| `headless`, `name`, timeouts, `yolo_assist`, `click_turnstile`, flags YOLO, `viewport` | Parámetros efectivos. |
| `yolo_weights_resolved` / `yolo_weights_cli` | Ruta efectiva y argumento CLI. |
| `final_url` | URL final (p. ej. en éxito); puede faltar en fallos tempranos. |
| `screenshots` | Lista de nombres de archivo en `screenshots/`. |

Las carpetas bajo `results/runs/` suelen estar en `.gitignore`; conserva las que quieras compartir copiándolas fuera del repo o usando otro mecanismo.

## Códigos de salida

| Código | Significado |
|--------|-------------|
| 0 | Éxito: URL contiene `/exito` y el cuerpo incluye el texto esperado. |
| 2 | `LAB_BASE_URL` inválida. |
| 3 | Timeout al cargar la página. |
| 4 | Sin token Turnstile a tiempo o error de Playwright esperando el token. |
| 5 | Botón Enviar sigue deshabilitado con token presente. |
| 6 | No hubo redirección a `/exito` tras enviar. |
| 7 | URL tras enviar no contiene `/exito`. |
| 8 | `/exito` sin el texto esperado en el cuerpo. |
| 9 | No apareció el campo Nombre. |
| 10 | Modo YOLO por defecto sin archivo de pesos resuelto. |
| 11 | Pesos presentes pero no se cargó YOLO (dependencias o archivo de modelo). |

## Detalles de implementación

- **Viewport**: por defecto `1366×960` CSS px (`DEFAULT_VIEWPORT` en `turnstile_camoufox/config.py`).
- **Token**: se usa `page.wait_for_function` sobre `document.querySelector('input[name="cf-turnstile-response"]')` para tolerar re-montajes de React.
- **Iframe Turnstile**: el contenido del desafío es cross-origin; la heurística DOM usa `bounding_box()` del iframe y offsets horizontales; YOLO opera sobre **píxeles compuestos** de la captura del viewport.
- **Heurística DOM** (`turnstile_camoufox.assist.try_click_turnstile_widget`): varios `mouse.click` en coordenadas de página y clics relativos con `iframe.click(position=...)`.

## Notas

- Turnstile puede negar token en entornos muy automatizados; `--keep-open` deja el navegador abierto para inspeccionar.
- Los pesos bajo `models/*.pt` y las carpetas `results/runs/` no deben subirse a git sin criterio (tamaño y datos locales).
