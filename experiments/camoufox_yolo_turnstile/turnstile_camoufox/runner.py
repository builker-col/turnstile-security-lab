"""Orquestación Camoufox + Playwright y escritura de resultados."""

from __future__ import annotations

import asyncio
import platform as pyplatform
import sys
from urllib.parse import urlparse

from camoufox.async_api import AsyncCamoufox
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import expect

from turnstile_camoufox.assist import (
    assist_turnstile_clicks,
    assist_turnstile_vision_clicks,
)
from turnstile_camoufox.config import (
    DEFAULT_TURNSTILE_IFRAME_WAIT_SEC,
    DEFAULT_VIEWPORT,
    DEFAULT_YOLO_WEIGHTS,
    EXPERIMENT_ROOT,
    resolve_yolo_weights,
)
from turnstile_camoufox.results_io import (
    finalize_run_json,
    iso_now,
    make_run_id,
    try_git_commit,
    write_run_json,
)
from turnstile_camoufox.vision import YoloTurnstileDetector


async def pause_for_user(*, reason: str) -> None:
    try:
        await asyncio.to_thread(
            input,
            f"{reason}\nPulsa Enter para cerrar el navegador… ",
        )
    except EOFError:
        await asyncio.sleep(5)


def load_yolo_detector_required(
    *,
    yolo_weights_cli: str | None,
) -> tuple[YoloTurnstileDetector | None, int | None]:
    """
    Modo YOLO por defecto: pesos existentes + detector cargado.
    Devuelve ``(detector, None)`` si OK, o ``(None, código_error)`` con 10 u 11.
    """
    wp = resolve_yolo_weights(yolo_weights_cli)
    if not wp.is_file():
        print(
            "Este experimento usa YOLO por defecto y exige un archivo de pesos.\n"
            f"No existe: {wp}\n"
            "Usa --yolo-weights RUTA, o TURNSTILE_YOLO_WEIGHTS, o coloca "
            f"turnstile_yolo.pt en {EXPERIMENT_ROOT / 'models'} "
            f"(ruta por defecto: {DEFAULT_YOLO_WEIGHTS}).\n"
            "Para solo heurística DOM sin modelo, pasa --click-turnstile.",
            file=sys.stderr,
        )
        return None, 10
    try:
        det = YoloTurnstileDetector(wp)
        print(f"YOLO cargado: {wp} | clases: {det.names}")
        return det, None
    except ImportError as e:
        print(
            "No se pudieron importar las dependencias YOLO (ultralytics, torch, …).\n"
            "Instala: pip install -r requirements.txt",
            file=sys.stderr,
        )
        print(f"Detalle: {e}", file=sys.stderr)
        return None, 11
    except Exception as e:
        print(
            f"No se pudo cargar el modelo YOLO desde {wp}: {e}",
            file=sys.stderr,
        )
        return None, 11


async def run(
    *,
    base_url: str,
    name: str,
    headless: bool,
    token_timeout_ms: int,
    nav_timeout_ms: int,
    keep_open_on_error: bool,
    click_turnstile: bool,
    use_yolo_assist: bool,
    yolo_weights: str | None,
    yolo_conf: float,
    turnstile_iframe_wait_sec: float,
) -> int:
    parsed = urlparse(base_url)
    if not parsed.scheme or not parsed.netloc:
        print(f"LAB_BASE_URL inválida: {base_url!r}", file=sys.stderr)
        return 2

    detector: YoloTurnstileDetector | None = None
    if use_yolo_assist:
        detector, err = load_yolo_detector_required(yolo_weights_cli=yolo_weights)
        if err is not None:
            return err

    run_dir = EXPERIMENT_ROOT / "results" / "runs" / make_run_id()
    shots_dir = run_dir / "screenshots"
    shots_dir.mkdir(parents=True, exist_ok=True)
    yolo_weights_resolved: str | None = (
        str(resolve_yolo_weights(yolo_weights)) if use_yolo_assist else None
    )
    run_doc: dict = {
        "run_id": run_dir.name,
        "started_at": iso_now(),
        "argv": list(sys.argv),
        "lab_base_url": base_url,
        "python_version": sys.version.split()[0],
        "python_full": sys.version,
        "platform": pyplatform.platform(),
        "git_commit": try_git_commit(),
        "headless": headless,
        "name": name,
        "token_timeout_ms": token_timeout_ms,
        "nav_timeout_ms": nav_timeout_ms,
        "keep_open_on_error": keep_open_on_error,
        "click_turnstile": click_turnstile,
        "yolo_assist": use_yolo_assist,
        "yolo_weights_resolved": yolo_weights_resolved,
        "yolo_weights_cli": yolo_weights,
        "yolo_conf": yolo_conf,
        "turnstile_iframe_wait_sec": turnstile_iframe_wait_sec,
        "viewport": dict(DEFAULT_VIEWPORT),
        "exit_code": None,
        "finished_at": None,
        "final_url": None,
    }
    write_run_json(run_dir / "run.json", run_doc)

    outcome: dict = {"code": None, "final_url": None}
    try:
        async with AsyncCamoufox(headless=headless) as browser:
            ctx_opts: dict = {"viewport": DEFAULT_VIEWPORT}
            if use_yolo_assist:
                ctx_opts["device_scale_factor"] = 1
            context = await browser.new_context(**ctx_opts)
            page = await context.new_page()
            page.set_default_timeout(max(nav_timeout_ms, token_timeout_ms))
            page.set_default_navigation_timeout(max(nav_timeout_ms, 90_000))

            print(f"Resultados de esta ejecución: {run_dir}")
            print(f"Navegando a {base_url} …")
            try:
                await page.goto(base_url, wait_until="load")
            except PlaywrightTimeoutError:
                print(
                    "Timeout al cargar la página. ¿Está `npm run dev` en marcha?",
                    file=sys.stderr,
                )
                await page.screenshot(path=str(shots_dir / "fail-goto.png"))
                outcome["code"] = 3
                if keep_open_on_error:
                    await pause_for_user(reason="Fallo: timeout al cargar la página.")
                return 3

            name_input = page.get_by_label("Nombre", exact=True)
            try:
                await name_input.wait_for(state="visible", timeout=nav_timeout_ms)
            except PlaywrightTimeoutError:
                print(
                    "No apareció el campo Nombre (¿clave de sitio Turnstile ausente "
                    "y solo ves el mensaje de error de configuración?).",
                    file=sys.stderr,
                )
                await page.screenshot(path=str(shots_dir / "fail-no-name-field.png"))
                outcome["code"] = 9
                if keep_open_on_error:
                    await pause_for_user(reason="Fallo: no apareció el campo Nombre.")
                return 9

            await name_input.scroll_into_view_if_needed()
            await name_input.click()
            await name_input.fill(name)
            print(f"Nombre escrito: {name!r}")

            print(
                "Si aparece el desafío Turnstile en el navegador, complétalo "
                "(p. ej. Verificar / checkbox) si hace falta; el script espera el token."
            )
            if use_yolo_assist:
                assert detector is not None
                print(
                    "Modo YOLO (por defecto): captura + inferencia "
                    "y fallback a clics por iframe…"
                )
                await assist_turnstile_vision_clicks(
                    page,
                    nav_timeout_ms=nav_timeout_ms,
                    detector=detector,
                    yolo_conf=yolo_conf,
                    iframe_wait_sec=turnstile_iframe_wait_sec,
                )
            elif click_turnstile:
                print(
                    "Modo --click-turnstile: intentando clic programático en el iframe del widget…"
                )
                await assist_turnstile_clicks(
                    page,
                    nav_timeout_ms=nav_timeout_ms,
                    iframe_wait_sec=turnstile_iframe_wait_sec,
                )

            print(
                f"Esperando token Turnstile (timeout {token_timeout_ms / 1000:.0f}s) …"
            )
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
                await page.screenshot(path=str(shots_dir / "fail-no-token.png"))
                outcome["code"] = 4
                if keep_open_on_error:
                    await pause_for_user(
                        reason="Fallo: sin token Turnstile (revisa la ventana)."
                    )
                return 4
            except PlaywrightError as e:
                print(f"Error de Playwright esperando el token: {e}", file=sys.stderr)
                await page.screenshot(path=str(shots_dir / "fail-token-error.png"))
                outcome["code"] = 4
                if keep_open_on_error:
                    await pause_for_user(reason="Fallo: error esperando el token.")
                return 4

            submit = page.get_by_role("button", name="Enviar")
            try:
                await expect(submit).to_be_enabled(timeout=10_000)
            except AssertionError:
                print("El botón Enviar sigue deshabilitado pese a tener token.", file=sys.stderr)
                await page.screenshot(path=str(shots_dir / "fail-disabled-submit.png"))
                outcome["code"] = 5
                if keep_open_on_error:
                    await pause_for_user(reason="Fallo: botón Enviar deshabilitado.")
                return 5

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
                await page.screenshot(path=str(shots_dir / "fail-after-submit.png"))
                outcome["code"] = 6
                if keep_open_on_error:
                    await pause_for_user(reason="Fallo: no hubo redirección a /exito.")
                return 6

            final_url = page.url
            if "/exito" not in final_url:
                print(f"URL inesperada tras enviar: {final_url}", file=sys.stderr)
                await page.screenshot(path=str(shots_dir / "fail-wrong-url.png"))
                outcome["code"] = 7
                if keep_open_on_error:
                    await pause_for_user(reason="Fallo: URL inesperada.")
                return 7

            body = await page.text_content("body")
            if body and "no eres un bot" in body:
                print(f"Éxito: {final_url}")
                outcome["code"] = 0
                outcome["final_url"] = final_url
                return 0

            print(
                "Se alcanzó /exito pero no se encontró el texto esperado en el cuerpo.",
                file=sys.stderr,
            )
            await page.screenshot(path=str(shots_dir / "fail-body.png"))
            outcome["code"] = 8
            if keep_open_on_error:
                await pause_for_user(reason="Fallo: cuerpo de /exito inesperado.")
            return 8
    finally:
        finalize_run_json(run_dir, outcome["code"], outcome["final_url"])
