"""
Experimento: Camoufox (Firefox endurecido) frente al formulario Turnstile del lab.

Prerrequisitos
--------------
1. Python 3.10+ recomendado.
2. Instalar dependencias (desde esta carpeta)::

       pip install -r requirements.txt

3. Descargar el binario de Camoufox (una vez por máquina). En Windows suele
   funcionar::

       camoufox fetch

   Si el comando no está en PATH::

       python -m camoufox fetch

4. Arrancar la app Next en otra terminal (directorio ``app/`` del repo)::

       npm install
       npm run dev

   Por defecto escucha en http://localhost:3000 .

5. Variables en ``app/.env.local`` (necesarias para que el widget y el servidor
   verifiquen correctamente)::

       NEXT_PUBLIC_TURNSTILE_SITE_KEY=...
       TURNSTILE_SECRET_KEY=...

Ejecución
---------
Variables de entorno opcionales:

- ``LAB_BASE_URL``: URL base (por defecto ``http://localhost:3000``).

Ejemplos::

    python run_experiment.py
    python run_experiment.py --headless
    LAB_BASE_URL=http://127.0.0.1:3000 python run_experiment.py --token-timeout 180
    python run_experiment.py --keep-open
    python run_experiment.py --click-turnstile

Si el navegador se cierra en cuanto falla Turnstile, usa ``--keep-open``: el
script espera a que pulses Enter antes de cerrar Camoufox (solo en salidas
con error).

Con ``--click-turnstile`` el script intenta varios clics con el ratón sobre el
iframe del widget (zona típica del checkbox a la **izquierda**, no solo el
centro). Desafíos extra o minijuegos pueden seguir requiriendo interacción
manual; en ``--headless`` el comportamiento del desafío puede diferir de una
ventana visible: suele ayudar headed + este flag. Si sigue fallando, completa
el cuadro a mano en la ventana: el script sigue esperando el token hasta
``--token-timeout``.

Código de salida: 0 solo si la URL final contiene ``/exito`` (verificación
servidor correcta). Cualquier otro caso termina con código distinto de cero.

Nota: Turnstile puede no emitir token en entornos automatizados; el script
informa el motivo y opcionalmente guarda una captura en ``artifacts/``.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

from camoufox.async_api import AsyncCamoufox
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import expect
from playwright.async_api import Error as PlaywrightError


def _artifacts_dir() -> Path:
    root = Path(__file__).resolve().parent
    out = root / "artifacts"
    out.mkdir(parents=True, exist_ok=True)
    return out


async def _pause_for_user(*, reason: str) -> None:
    """Evita que Camoufox se cierre al instante; útil para depurar Turnstile."""
    try:
        await asyncio.to_thread(
            input,
            f"{reason}\nPulsa Enter para cerrar el navegador… ",
        )
    except EOFError:
        await asyncio.sleep(5)


async def _try_click_turnstile_widget(page, *, locate_timeout_ms: int) -> bool:
    """Intenta clics sobre el iframe host de Turnstile (cross-origin).

    El checkbox suele estar a la **izquierda** del iframe; un solo clic al
    centro a menudo no lo activa. Se prueban varias posiciones relativas.

    Devuelve True si hubo al menos un iframe candidato y se ejecutaron clics;
    False si no hay iframe aún (p. ej. modo managed) o no hubo candidatos visibles.
    """
    iframe_sel = (
        'iframe[src*="turnstile"], iframe[src*="challenges.cloudflare.com"], '
        'iframe[src*="cloudflare.com/cdn-cgi"]'
    )
    candidates = page.locator(iframe_sel)
    try:
        await candidates.first.wait_for(state="attached", timeout=locate_timeout_ms)
    except (PlaywrightTimeoutError, PlaywrightError):
        return False

    clicked_any = False
    try:
        n = await candidates.count()
        for i in range(min(n, 5)):
            iframe = candidates.nth(i)
            if not await iframe.is_visible():
                continue
            try:
                await iframe.scroll_into_view_if_needed(timeout=locate_timeout_ms)
            except PlaywrightTimeoutError:
                pass

            box = await iframe.bounding_box()
            if not box or box.get("width", 0) < 4 or box.get("height", 0) < 4:
                try:
                    await iframe.click(timeout=locate_timeout_ms, force=True)
                    clicked_any = True
                except PlaywrightError:
                    continue
                await asyncio.sleep(0.12)
                continue

            w = float(box["width"])
            h = float(box["height"])
            bx = float(box["x"])
            by = float(box["y"])
            mid_y = by + h / 2

            # Posiciones en coords de página (ratón): prioridad zona checkbox (izquierda).
            page_points: list[tuple[float, float]] = [
                (bx + max(8.0, w * 0.14), mid_y),
                (bx + max(8.0, w * 0.22), mid_y),
                (bx + w * 0.5, mid_y),
                (bx + max(6.0, w * 0.08), mid_y),
            ]

            for cx, cy in page_points:
                try:
                    await page.mouse.move(cx, cy)
                    await page.mouse.click(cx, cy)
                    clicked_any = True
                    await asyncio.sleep(0.12)
                except PlaywrightError:
                    continue

            # Refuerzo: clics relativos al propio elemento (a veces registra mejor el hit).
            try:
                rel_x = max(10, int(w * 0.18))
                rel_y = int(h / 2)
                await iframe.click(
                    position={"x": rel_x, "y": rel_y},
                    timeout=locate_timeout_ms,
                    delay=80,
                    force=True,
                )
                clicked_any = True
                await asyncio.sleep(0.12)
            except PlaywrightError:
                pass

        return clicked_any
    except PlaywrightError:
        return clicked_any


async def _assist_turnstile_clicks(page, *, nav_timeout_ms: int) -> None:
    """Hasta dos rondas de clics, con espera para que el iframe pinte el checkbox."""
    locate_ms = min(10_000, max(3_000, nav_timeout_ms))
    for attempt in (1, 2):
        if attempt == 1:
            await asyncio.sleep(1.0)
        ok = await _try_click_turnstile_widget(page, locate_timeout_ms=locate_ms)
        print(
            f"Clic asistido Turnstile (ronda {attempt}/2): "
            f"{'clics en iframe(s)' if ok else 'sin iframe visible / sin hit'}"
        )
        if attempt == 1:
            await asyncio.sleep(0.85)


async def _run(
    *,
    base_url: str,
    name: str,
    headless: bool,
    token_timeout_ms: int,
    nav_timeout_ms: int,
    keep_open_on_error: bool,
    click_turnstile: bool,
) -> int:
    parsed = urlparse(base_url)
    if not parsed.scheme or not parsed.netloc:
        print(f"LAB_BASE_URL inválida: {base_url!r}", file=sys.stderr)
        return 2

    async with AsyncCamoufox(headless=headless) as browser:
        context = await browser.new_context()
        page = await context.new_page()
        # No acotar todo al nav_timeout: mientras Turnstile carga pueden pasar
        # minutos; las acciones concretas llevan su propio timeout.
        page.set_default_timeout(max(nav_timeout_ms, token_timeout_ms))
        page.set_default_navigation_timeout(max(nav_timeout_ms, 90_000))

        print(f"Navegando a {base_url} …")
        try:
            # "load" espera recursos; el campo sigue siendo de un Client Component,
            # así que además esperamos a que el input sea visible (post-hidratación).
            await page.goto(base_url, wait_until="load")
        except PlaywrightTimeoutError:
            print(
                "Timeout al cargar la página. ¿Está `npm run dev` en marcha?",
                file=sys.stderr,
            )
            await page.screenshot(path=str(_artifacts_dir() / "fail-goto.png"))
            exit_code = 3
            if keep_open_on_error:
                await _pause_for_user(reason="Fallo: timeout al cargar la página.")
            return exit_code

        name_input = page.get_by_label("Nombre", exact=True)
        try:
            await name_input.wait_for(state="visible", timeout=nav_timeout_ms)
        except PlaywrightTimeoutError:
            print(
                "No apareció el campo Nombre (¿clave de sitio Turnstile ausente "
                "y solo ves el mensaje de error de configuración?).",
                file=sys.stderr,
            )
            await page.screenshot(path=str(_artifacts_dir() / "fail-no-name-field.png"))
            exit_code = 9
            if keep_open_on_error:
                await _pause_for_user(reason="Fallo: no apareció el campo Nombre.")
            return exit_code

        await name_input.scroll_into_view_if_needed()
        await name_input.click()
        await name_input.fill(name)
        print(f"Nombre escrito: {name!r}")

        print(
            "Si aparece el desafío Turnstile en el navegador, complétalo "
            "(p. ej. Verificar / checkbox) si hace falta; el script espera el token."
        )
        if click_turnstile:
            print(
                "Modo --click-turnstile: intentando clic programático en el iframe del widget…"
            )
            await _assist_turnstile_clicks(page, nav_timeout_ms=nav_timeout_ms)

        print(
            f"Esperando token Turnstile (timeout {token_timeout_ms / 1000:.0f}s) …"
        )
        # No usar un único Locator con expect: React puede reemplazar el nodo
        # al montar el widget y Playwright falla; wait_for_function reevalúa el DOM.
        try:
            await page.wait_for_function(
                """() => {
                    const el = document.querySelector(
                      'input[name="cf-turnstile-response"]'
                    );
                    return !!(el && (el.value || "").trim().length > 0);
                }""",
                timeout=token_timeout_ms,
            )
        except PlaywrightTimeoutError:
            print(
                "No se recibió token en cf-turnstile-response a tiempo. "
                "Turnstile puede estar bloqueando la sesión o requiere interacción.",
                file=sys.stderr,
            )
            await page.screenshot(path=str(_artifacts_dir() / "fail-no-token.png"))
            exit_code = 4
            if keep_open_on_error:
                await _pause_for_user(
                    reason="Fallo: sin token Turnstile (revisa la ventana)."
                )
            return exit_code
        except PlaywrightError as e:
            print(f"Error de Playwright esperando el token: {e}", file=sys.stderr)
            await page.screenshot(path=str(_artifacts_dir() / "fail-token-error.png"))
            exit_code = 4
            if keep_open_on_error:
                await _pause_for_user(reason="Fallo: error esperando el token.")
            return exit_code

        submit = page.get_by_role("button", name="Enviar")
        try:
            await expect(submit).to_be_enabled(timeout=10_000)
        except AssertionError:
            print("El botón Enviar sigue deshabilitado pese a tener token.", file=sys.stderr)
            await page.screenshot(path=str(_artifacts_dir() / "fail-disabled-submit.png"))
            exit_code = 5
            if keep_open_on_error:
                await _pause_for_user(reason="Fallo: botón Enviar deshabilitado.")
            return exit_code

        print("Enviando formulario …")
        await submit.click()
        try:
            await page.wait_for_url("**/exito**", timeout=nav_timeout_ms)
        except PlaywrightTimeoutError:
            final = page.url
            print(f"No se alcanzó /exito a tiempo. URL actual: {final}", file=sys.stderr)
            alert = page.get_by_role("alert")
            try:
                if await alert.count():
                    text = (await alert.first.text_content() or "").strip()
                    if text:
                        print(f"Mensaje en página: {text}", file=sys.stderr)
            except Exception:
                pass
            await page.screenshot(path=str(_artifacts_dir() / "fail-after-submit.png"))
            exit_code = 6
            if keep_open_on_error:
                await _pause_for_user(reason="Fallo: no hubo redirección a /exito.")
            return exit_code

        final_url = page.url
        if "/exito" not in final_url:
            print(f"URL inesperada tras enviar: {final_url}", file=sys.stderr)
            await page.screenshot(path=str(_artifacts_dir() / "fail-wrong-url.png"))
            exit_code = 7
            if keep_open_on_error:
                await _pause_for_user(reason="Fallo: URL inesperada.")
            return exit_code

        body = await page.text_content("body")
        if body and "no eres un bot" in body:
            print(f"Éxito: {final_url}")
            return 0

        print(
            "Se alcanzó /exito pero no se encontró el texto esperado en el cuerpo.",
            file=sys.stderr,
        )
        await page.screenshot(path=str(_artifacts_dir() / "fail-body.png"))
        exit_code = 8
        if keep_open_on_error:
            await _pause_for_user(reason="Fallo: cuerpo de /exito inesperado.")
        return exit_code


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Experimento Camoufox contra el formulario Turnstile del lab.",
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
            "Tras rellenar el nombre, espera ~1s y hace varias rondas de clics "
            "sobre el iframe Turnstile (izquierda/centro), no solo el centro."
        ),
    )
    args = parser.parse_args()

    base_url = os.environ.get("LAB_BASE_URL", "https://rentpana.com/auth").rstrip("/")
    token_ms = max(1, args.token_timeout) * 1000
    nav_ms = max(1, args.nav_timeout) * 1000

    code = asyncio.run(
        _run(
            base_url=base_url,
            name=args.name,
            headless=args.headless,
            token_timeout_ms=token_ms,
            nav_timeout_ms=nav_ms,
            keep_open_on_error=args.keep_open,
            click_turnstile=args.click_turnstile,
        )
    )
    raise SystemExit(code)


if __name__ == "__main__":
    main()
