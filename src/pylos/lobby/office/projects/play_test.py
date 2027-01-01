"""Chạy thử trang/game của dự án trong trình duyệt không màn hình: mở, chạm, vuốt, báo lỗi JavaScript và hình có đổi không.

Code trong dự án do AI viết nên trang không được ra ngoài: mọi yêu cầu chỉ được trả bằng file trong kho (nhánh đang thử),
CSP chặn kết nối nơi khác, mỗi lần chạy có giới hạn thời gian. Cần Playwright + Chromium, thiếu thì trả hướng dẫn cài."""

from __future__ import annotations

import asyncio
import getpass
import logging
import mimetypes
import os
import sys
from typing import Any
from urllib.parse import unquote, urlsplit

from pylos.lobby.office.projects.repo import ProjectError, Projects

log = logging.getLogger(__name__)

ORIGIN = "http://game.local"
CSP = (f"default-src 'none'; script-src {ORIGIN} 'unsafe-inline' 'unsafe-eval' blob:; style-src {ORIGIN} 'unsafe-inline'; "
       f"img-src {ORIGIN} data: blob:; font-src {ORIGIN} data:; media-src {ORIGIN} data: blob:; connect-src {ORIGIN}; "
       "worker-src blob:; frame-src 'none'; base-uri 'none'; form-action 'none'")
WIDTH, HEIGHT = 390, 780  # cỡ điện thoại
TOTAL_SECONDS = 60
MAX_ACTIONS = 12
MAX_ERRORS = 10
TYPES = {".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css", ".html": "text/html", ".json": "application/json"}
_ONE_AT_A_TIME = asyncio.Lock()  # mỗi trình duyệt tốn vài trăm MB
ARGS = ["--overscroll-history-navigation=0", "--disable-features=OverscrollHistoryNavigation"]  # vuốt ngang trong game không được "quay lại trang trước"


class PlayTestUnavailable(Exception):
    pass


def install_hint(cause: str = "") -> str:
    user = getpass.getuser() if hasattr(os, "getuid") else "<user chạy bot>"
    why = f" Lỗi gặp phải: {cause[:400]}." if cause else ""
    return (f"Chưa chạy thử được vì trình duyệt trên máy chủ chưa dùng được.{why} Chủ cần chạy trên máy chủ (một lần): "
            f"(1) uv pip install --python {sys.executable} playwright  (2) sudo {sys.executable} -m playwright install-deps chromium  "
            f"(3) sudo -u {user} {sys.executable} -m playwright install chromium")


def _percent(value: Any, size: int, default: float = 50) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = default
    return min(99.0, max(1.0, number)) * size / 100


async def _launch(api: Any) -> Any:
    path = os.environ.get("PYLOS_CHROMIUM") or None
    try:
        return await api.chromium.launch(executable_path=path, chromium_sandbox=True, args=ARGS)
    except Exception as first:  # noqa: BLE001 - máy không cho tạo sandbox (chạy bằng root, AppArmor...)
        try:
            browser = await api.chromium.launch(executable_path=path, args=ARGS)
        except Exception:  # noqa: BLE001
            lines = [line.strip() for line in str(first).splitlines() if line.strip(" ╔╗╚╝═║")]
            raise PlayTestUnavailable(install_hint(" | ".join(lines[:4]))) from first
        log.warning("Chromium chạy không có sandbox (%s)", str(first).splitlines()[0][:200])
        return browser


async def play(store: Projects, project: str, branch: str, actions: list[Any]) -> dict[str, Any]:
    """Trả báo cáo cho agent. `actions`: [{loai: cham|vuot|cho, x, y, x2, y2, giay}], toạ độ theo phần trăm màn hình."""
    files = await asyncio.to_thread(store.files, project, branch)
    if not any(f["path"] == "index.html" for f in files):
        raise ProjectError(f"Nhánh {branch} không có index.html ở thư mục gốc.")
    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise PlayTestUnavailable(install_hint(f"chưa có thư viện playwright ({exc})")) from None
    report: dict[str, Any] = {"nhanh": branch, "man_hinh": f"{WIDTH}x{HEIGHT} (điện thoại, cảm ứng)", "loi_js": [], "canh_bao": [],
                              "thao_tac": []}

    def keep(key: str, text: str) -> None:
        if len(report[key]) < MAX_ERRORS and text[:300] not in report[key]:
            report[key].append(text[:300])

    async def serve(route: Any) -> None:
        url = urlsplit(route.request.url)
        if f"{url.scheme}://{url.netloc}" != ORIGIN:
            keep("canh_bao", f"trang cố gọi ra ngoài (đã chặn): {route.request.url[:150]}")
            return await route.abort()
        name = unquote(url.path).lstrip("/") or "index.html"
        try:
            data = await asyncio.to_thread(store.raw, project, name, branch)
        except ProjectError:
            if name != "favicon.ico":
                keep("canh_bao", f"thiếu file: {name}")
            return await route.fulfill(status=404, body="")
        suffix = "." + name.rsplit(".", 1)[-1].lower()
        kind = TYPES.get(suffix) or mimetypes.guess_type(name)[0] or "text/plain"
        if kind.startswith("text/") or kind == "application/json":
            kind += "; charset=utf-8"
        await route.fulfill(status=200, body=data, headers={"Content-Type": kind, "Content-Security-Policy": CSP})

    async def run(browser: Any) -> None:
        context = await browser.new_context(viewport={"width": WIDTH, "height": HEIGHT}, has_touch=True, is_mobile=True)
        await context.route("**/*", serve)
        page = await context.new_page()
        page.on("pageerror", lambda exc: keep("loi_js", str(exc)))
        page.on("console", lambda m: keep("loi_js" if m.type == "error" else "canh_bao", m.text) if m.type in ("error", "warning") else None)
        page.on("dialog", lambda d: asyncio.ensure_future(d.dismiss()))
        await page.goto(f"{ORIGIN}/index.html", wait_until="load", timeout=15_000)
        await page.wait_for_timeout(800)
        first = await page.screenshot()
        await page.wait_for_timeout(1000)
        last = await page.screenshot()
        report["tu_chuyen_dong"] = first != last
        touch = await context.new_cdp_session(page)
        for index, action in enumerate(actions[:MAX_ACTIONS], 1):
            action = action if isinstance(action, dict) else {}
            kind = str(action.get("type") or "tap")
            x, y = _percent(action.get("x"), WIDTH), _percent(action.get("y"), HEIGHT)
            if kind == "wait":
                await page.wait_for_timeout(int(min(5.0, max(0.1, float(action.get("seconds") or 1))) * 1000))
            elif kind == "swipe":
                x2, y2 = _percent(action.get("x2"), WIDTH), _percent(action.get("y2"), HEIGHT)
                await touch.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
                for step in range(1, 9):
                    point = {"x": x + (x2 - x) * step / 8, "y": y + (y2 - y) * step / 8}
                    await touch.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [point]})
                    await page.wait_for_timeout(25)
                await touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            else:
                await page.touchscreen.tap(x, y)
            await page.wait_for_timeout(300)
            now = await page.screenshot()
            report["thao_tac"].append({"buoc": index, "type": kind, "man_hinh_doi": now != last})
            last = now
        report["chu_tren_man_hinh"] = (await page.evaluate("() => document.body ? document.body.innerText : ''"))[:600]

    async with _ONE_AT_A_TIME:
        async with async_playwright() as api:
            browser = await _launch(api)
            try:
                await asyncio.wait_for(run(browser), TOTAL_SECONDS)
            except asyncio.TimeoutError:
                keep("loi_js", "Trang bị treo hoặc chạy quá lâu (có thể có vòng lặp vô hạn).")
            except Exception as exc:  # noqa: BLE001 - lỗi của trang là kết quả cần báo
                keep("loi_js", f"Không chạy thử được tiếp: {str(exc).splitlines()[0]}")
            finally:
                try:
                    await asyncio.wait_for(browser.close(), 10)
                except Exception:  # noqa: BLE001 - trang treo: thoát Playwright sẽ diệt trình duyệt
                    pass
    report["ghi_chu"] = "Máy chỉ kiểm được lỗi và hình có đổi không; game có vui, có đúng luật không thì chủ phải tự chơi."
    return report


__all__ = ["PlayTestUnavailable", "install_hint", "play"]
