"""Clics asistidos sobre el widget Turnstile (DOM y modo visión + YOLO)."""

from __future__ import annotations

import asyncio
import sys

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from turnstile_camoufox.vision import YoloTurnstileDetector, decode_screenshot_png


async def try_click_turnstile_widget(page, *, locate_timeout_ms: int) -> bool:
    """Intenta clics sobre el iframe host de Turnstile (cross-origin)."""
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


async def assist_turnstile_clicks(
    page,
    *,
    nav_timeout_ms: int,
    iframe_wait_sec: float,
) -> None:
    locate_ms = min(10_000, max(3_000, nav_timeout_ms))
    for attempt in (1, 2):
        if attempt == 1:
            if iframe_wait_sec > 0:
                print(
                    f"Esperando {iframe_wait_sec:.1f}s a que cargue el iframe Turnstile…"
                )
                await asyncio.sleep(float(iframe_wait_sec))
        ok = await try_click_turnstile_widget(page, locate_timeout_ms=locate_ms)
        print(
            f"Clic asistido Turnstile (ronda {attempt}/2): "
            f"{'clics en iframe(s)' if ok else 'sin iframe visible / sin hit'}"
        )
        if attempt == 1:
            await asyncio.sleep(0.85)


async def assist_turnstile_vision_clicks(
    page,
    *,
    nav_timeout_ms: int,
    detector: YoloTurnstileDetector,
    yolo_conf: float,
    iframe_wait_sec: float,
) -> None:
    """Captura + YOLO; si no hay clic útil, heurística de iframe (requiere detector cargado)."""
    locate_ms = min(10_000, max(3_000, nav_timeout_ms))
    for attempt in (1, 2):
        if attempt == 1:
            if iframe_wait_sec > 0:
                print(
                    f"Esperando {iframe_wait_sec:.1f}s a que cargue el iframe Turnstile…"
                )
                await asyncio.sleep(float(iframe_wait_sec))
        vp = page.viewport_size
        vw, vh = int(vp["width"]), int(vp["height"])
        yolo_clicked = False
        try:
            png = await page.screenshot(type="png")
            img = decode_screenshot_png(png)
            res = detector.suggest(
                img,
                viewport_css_width=vw,
                viewport_css_height=vh,
                conf_min=float(yolo_conf),
            )
            if res.should_click and res.click_page is not None:
                cx, cy = res.click_page
                await page.mouse.move(cx, cy)
                await page.mouse.click(cx, cy)
                yolo_clicked = True
                print(
                    f"Clic YOLO ({res.class_name} conf={res.confidence:.2f}) "
                    f"en página ({cx:.1f}, {cy:.1f})"
                )
            elif res.class_name == "success_mark":
                print(
                    f"YOLO: success_mark (conf={res.confidence:.2f}); "
                    "sin clic en checkbox, se prueba fallback DOM."
                )
            else:
                print(
                    f"YOLO: sin clic útil (clase={res.class_name!r}, "
                    f"conf={res.confidence:.2f}); fallback DOM."
                )
        except Exception as e:
            print(f"Error captura/inferencia YOLO: {e}", file=sys.stderr)

        if not yolo_clicked:
            ok = await try_click_turnstile_widget(page, locate_timeout_ms=locate_ms)
            print(
                f"Asistencia visión (ronda {attempt}/2): sin clic YOLO; "
                f"fallback DOM: {'clics en iframe(s)' if ok else 'sin iframe / sin hit'}"
            )
        else:
            print(
                f"Asistencia visión (ronda {attempt}/2): clic YOLO; "
                "sin ronda DOM adicional."
            )
            await asyncio.sleep(0.12)
        if attempt == 1:
            await asyncio.sleep(0.85)
