"""Server giao diện quản lý: FastAPI, chỉ lắng nghe 127.0.0.1.

Bảo mật (PLAN.md mục 11.5):
- Mọi /api/* (trừ /api/auth/*) cần header `Authorization: Bearer <ADMIN_TOKEN>` hoặc token phiên của đăng nhập Gmail
  (OAuth riêng của PyloS, chỉ ADMIN_EMAIL được nhận; xem /api/auth/google/*).
- Header Host phải là 127.0.0.1/localhost đúng cổng (chặn DNS rebinding).
- Yêu cầu ghi có Origin thì Origin phải là chính trang này; không bật CORS.
- API không bao giờ trả về token/khóa; chỉ trả "đã đặt / chưa đặt".
- Trang tĩnh có CSP chặt: chỉ chạy script/style của chính nó.
"""

from __future__ import annotations

import asyncio
import glob
import hmac
import json
import logging
import os
import re
import threading
from pathlib import Path
from typing import Any, Callable

from fastapi import Body, FastAPI, HTTPException, Request
from starlette.background import BackgroundTask
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

import httpx

from pylos.gate.side_gate.vps import bot_process, remote_server
from pylos.lobby.dispatch.handover import handover, handover_job
from pylos.management.owner.admin_web import google_login
from pylos.management.owner.admin_web.google_login import TTL_SECONDS, PendingLogins
from pylos.management.owner.admin_web.admin_sessions import AdminDevices, AdminSessions
from pylos.management.owner.admin_web import agent_life_api, agents_api, projects_api, settings_file
from pylos.lobby.dispatch.registry.agent_registry import SOUL_FILE, AgentRegistry
from pylos.residential.common_room.chat_room.room_store import ROOM_ID
from pylos.lobby.office.model_calls import ModelCalls, call_trace, settings_lookup
from pylos.residential.residents.pylos import EchoAgent, GeminiAgent, PromptBuilder, ToolContext, Turn, discover
from pylos.lobby.dispatch.shared.config import ConfigError, Settings
from pylos.lobby.dispatch.shared.storage import MODEL_FLEXIBLE, MODEL_MODES, MODES, ActiveModelStore, ActivityStore, FailedStore, GroupStore, HistoryStore, MemoryDataStore, StatsStore, UsageStore, atomic_write_text
from pylos.lobby.dispatch.shared.data_stores import safe_name
from pylos.lobby.dispatch.shared.long_term_memory import LongTermMemory
from pylos.gate.main_gate.zalo.reply_formatting import split_message
from pylos.lobby.dispatch.clock.vietnam_time import now_ms, now_vn
from pylos.gate.main_gate.zalo import ZaloClient, ZaloError
from pylos.lobby.dispatch.shared.userdata_paths import ADMIN_DEVICES_FILE, CHAT_ACTIVITY_FILE, DAILY_STATS_FILE, FAILED_REPLIES_FILE, GROUP_SETTINGS_FILE, PENDING_UPDATES_FILE, TOKEN_USAGE_FILE, UPDATE_REQUEST

log = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).parent / "static"
WORKSPACE_FILES = {"SYSTEM": "SYSTEM.md", "MEMORY": "MEMORY.md"}
MAX_WORKSPACE_CHARS = 200_000
LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
_LOG_LINE = re.compile(r"^\d{4}-\d{2}-\d{2} [\d:,]+ (DEBUG|INFO|WARNING|ERROR|CRITICAL) ")

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


class AdminContext:
    """Đọc lại .env ở mỗi yêu cầu để trang Cài đặt có hiệu lực ngay trong giao diện."""

    def __init__(self, env_path: Path, base_dir: Path, restart: Callable[[], None] | None = None) -> None:
        self.env_path = env_path
        self.base_dir = base_dir
        # Ứng dụng quản lý (cửa sổ + khay) chứa server này thì tự mở lại chính nó; None = `bot admin` chạy riêng.
        self.restart = restart

    def settings(self) -> Settings:
        return Settings.from_env({**os.environ, **settings_file.read_values(self.env_path)}, base_dir=self.base_dir)


def _error(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status, headers=SECURITY_HEADERS)


def create_app(ctx: AdminContext, port: int) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    allowed_origins = {f"http://{h}" for h in allowed_hosts}
    sessions = AdminSessions()

    def _public_origin() -> str | None:
        """Origin của ADMIN_PUBLIC_URL (chỉ scheme://host[:port]), None nếu chưa đặt hoặc đặt sai."""
        from urllib.parse import urlsplit

        try:
            url = ctx.settings().admin_public_url
        except ConfigError:
            return None
        parts = urlsplit(url)
        if parts.scheme not in ("https", "http") or not parts.netloc:
            return None
        return f"{parts.scheme}://{parts.netloc}".lower()

    def devices() -> AdminDevices:
        return AdminDevices(ctx.settings().system_dir / ADMIN_DEVICES_FILE)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        host = request.headers.get("host", "").lower()
        public = _public_origin()
        # Sau nginx (ADMIN_PUBLIC_URL, vd https://unousgrowth.com): nhận thêm đúng host đó; server vẫn chỉ nghe 127.0.0.1.
        if host not in allowed_hosts and not (public and host == public.split("://", 1)[1]):
            return _error(400, "Host không hợp lệ. Hãy mở bằng http://127.0.0.1:%d" % port)
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if origin is not None and origin not in allowed_origins and origin != public:
                return _error(403, "Origin không hợp lệ")
            if request.headers.get("sec-fetch-site") == "cross-site":
                return _error(403, "Yêu cầu từ trang khác bị chặn")
        path = request.url.path
        if path.startswith("/api/") and not path.startswith("/api/auth/"):
            try:
                token = ctx.settings().admin_token
            except ConfigError as exc:
                return _error(500, f"Lỗi cấu hình .env: {exc}")
            supplied = request.headers.get("authorization", "")
            by_token = bool(token) and hmac.compare_digest(supplied.encode(), f"Bearer {token}".encode())
            bearer = supplied.removeprefix("Bearer ").strip()
            if not by_token and not sessions.valid(bearer) and not devices().valid(bearer):
                return _error(401, "Sai hoặc thiếu mã truy cập")
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    @app.exception_handler(ConfigError)
    async def config_error(request: Request, exc: ConfigError) -> JSONResponse:
        return _error(400, str(exc))

    # ---------- đăng nhập bằng Google (không cần mã truy cập; không qua web bot lịch) ----------

    pending = PendingLogins()

    def _base_url() -> str:
        try:
            public = ctx.settings().admin_public_url
        except ConfigError:
            public = ""
        return public or f"http://127.0.0.1:{port}"

    def _google_ready() -> bool:
        try:
            s = ctx.settings()
        except ConfigError:
            return False
        return bool(s.admin_google_client_id and s.admin_google_client_secret and s.admin_email)

    def _page(title: str, text: str, status: int = 200) -> Response:
        html = ("<!doctype html><meta charset=utf-8><title>PyloS</title>"
                "<body style='font-family:sans-serif;background:#0A0A0A;color:#FFD60A;padding:2rem'>"
                f"<h1>{title}</h1><p style='color:#F5F5F0'>{text}</p>")
        return Response(html, status_code=status, media_type="text/html", headers=SECURITY_HEADERS)

    @app.get("/api/auth/options")
    async def auth_options() -> dict[str, Any]:
        return {"google": _google_ready()}

    @app.post("/api/auth/google/start")
    async def google_start() -> JSONResponse:
        if not _google_ready():
            return _error(400, "Chưa cấu hình ADMIN_GOOGLE_CLIENT_ID, ADMIN_GOOGLE_CLIENT_SECRET và ADMIN_EMAIL")
        code = pending.start()
        return JSONResponse({"code": code, "url": f"{_base_url()}/api/auth/google/begin?code={code}", "expiresIn": TTL_SECONDS},
                            headers=SECURITY_HEADERS)

    @app.get("/api/auth/google/begin")
    async def google_begin(code: str = "") -> Response:
        item = pending.get(code) if re.fullmatch(r"[0-9a-f]{32}", code) else None
        if item is None or item["status"] != "pending" or not _google_ready():
            return _page("Mã không hợp lệ", "Quay lại trang quản lý và bấm đăng nhập lại.", 400)
        settings = ctx.settings()
        url = google_login.auth_url(settings.admin_google_client_id, f"{_base_url()}/api/auth/google/callback",
                                    f"{code}.{item['nonce']}", item["verifier"], settings.admin_email)
        return Response(status_code=302, headers={**SECURITY_HEADERS, "Location": url})

    @app.get("/api/auth/google/callback")
    async def google_callback(code: str = "", state: str = "", error: str = "") -> Response:
        login, _, nonce = state.partition(".")
        item = pending.get(login) if re.fullmatch(r"[0-9a-f]{32}", login) else None
        if item is None or item["status"] != "pending" or not hmac.compare_digest(item["nonce"], nonce):
            return _page("Phiên không hợp lệ", "Mã đăng nhập sai hoặc đã hết hạn. Quay lại trang quản lý và thử lại.", 400)
        if error or not code:
            pending.finish(login, "denied")
            return _page("Đã huỷ", "Bạn đã huỷ đăng nhập Google.")
        settings = ctx.settings()
        try:
            claims = await google_login.exchange(code, item["verifier"], f"{_base_url()}/api/auth/google/callback",
                                                 settings.admin_google_client_id, settings.admin_google_client_secret)
        except (ValueError, httpx.HTTPError) as exc:
            log.warning("Đăng nhập Google lỗi: %s", exc)
            pending.finish(login, "denied")
            return _page("Đăng nhập lỗi", "Không xác minh được với Google. Xem log của trang quản lý.", 502)
        email = str(claims.get("email") or "")
        if not google_login.email_allowed(email, settings.admin_email):
            pending.finish(login, "denied", email)
            return _page("Không có quyền", f"{email} không phải Gmail của chủ hệ thống.", 403)
        pending.finish(login, "approved", email)
        return _page("Đã đăng nhập", "Quay lại trang quản lý, nó sẽ tự vào trong vài giây.")

    @app.post("/api/auth/google/poll")
    async def google_poll(body: dict[str, Any] = Body(...)) -> JSONResponse:
        code = str(body.get("code") or "")
        if not re.fullmatch(r"[0-9a-f]{32}", code):
            return _error(400, "Mã không hợp lệ")
        item = pending.take(code)
        if item is None:
            return JSONResponse({"status": "expired"}, headers=SECURITY_HEADERS)
        if item["status"] == "denied":
            who = f"Gmail {item['email']} không phải" if item["email"] else "Đăng nhập không thành công, hoặc không phải"
            return JSONResponse({"status": "denied", "message": f"{who} tài khoản của chủ hệ thống."}, headers=SECURITY_HEADERS)
        if item["status"] != "approved":
            return JSONResponse({"status": "pending"}, headers=SECURITY_HEADERS)
        email = item["email"]
        device = str(body.get("device") or "").strip()
        if device:
            # Ứng dụng ở máy khác (ZaloBot.exe) xin khoá dài hạn để điều khiển trang này.
            log.info("Cấp khoá thiết bị cho %s (Google %s)", device[:80], email)
            return JSONResponse({"status": "ok", "token": devices().issue(email, device), "email": email}, headers=SECURITY_HEADERS)
        log.info("Đăng nhập trang quản lý bằng Google %s", email)
        return JSONResponse({"status": "ok", "token": sessions.issue(email), "email": email}, headers=SECURITY_HEADERS)

    # ---------- trang tĩnh ----------

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    # ---------- tổng quan & điều khiển ----------

    @app.get("/api/status")
    def status() -> dict[str, Any]:
        settings = ctx.settings()
        info = bot_process.status_info(settings)
        alerts = []
        if settings.personal:
            if not settings.zalo_session_file.is_file():
                alerts.append("Chưa đăng nhập acc Zalo cá nhân: vào Cài đặt → Đăng nhập bằng mã QR.")
        elif not info["zalo_token_set"]:
            alerts.append("Chưa kết nối Zalo: đặt ZALO_BOT_TOKEN, hoặc dùng acc Zalo cá nhân "
                          "(Cài đặt → Đăng nhập bằng mã QR).")
        if not info["gemini_key_set"]:
            alerts.append("Chưa đặt GEMINI_API_KEY (trang Cài đặt).")
        if not info["owner_set"]:
            alerts.append("Chưa đặt OWNER_ZALO_ID: chưa ai dùng được lệnh /allow, /mode trên Zalo.")
        try:
            info["updates_pending"] = int((settings.system_dir / PENDING_UPDATES_FILE).read_text(encoding="utf-8").strip() or 0)
        except (OSError, ValueError):
            info["updates_pending"] = 0
        if info["failed_pending"]:
            alerts.append(f"{info['failed_pending']} tin gửi lỗi chưa xử lý (trang Tin lỗi).")
        last_poll = info.get("last_poll_at")
        if info["running"] and settings.receive_mode in ("polling", "personal") and last_poll and now_ms() - int(last_poll) > 180_000:
            alerts.append("Bot đang chạy nhưng hơn 3 phút chưa nhận được phản hồi từ Zalo (mất mạng?).")
        if info["token_budget"] and info["tokens_today"] >= info["token_budget"]:
            alerts.append("Đã hết hạn mức token hôm nay: nhóm chế độ all đang chạy như default.")
        return {
            **info,
            "alerts": alerts,
            "days": StatsStore(settings.data_dir / DAILY_STATS_FILE).days(14),
            "show_history": settings.admin_show_history,
            "now": now_ms(),
        }

    @app.post("/api/bot/{action}")
    def control(action: str) -> dict[str, Any]:
        settings = ctx.settings()
        actions = {"start": bot_process.start, "stop": bot_process.stop, "restart": bot_process.restart}
        if action not in actions:
            raise HTTPException(404, "Không có thao tác này")
        try:
            result = actions[action](settings, bot_process.BOT)
        except ConfigError as exc:
            return {"ok": False, "message": f"Lỗi cấu hình: {exc}"}
        return {"ok": result.ok, "message": result.message}

    @app.post("/api/admin/restart")
    def restart_admin() -> dict[str, Any]:
        """Khởi động lại chính giao diện này (nạp code mới sau khi cập nhật). Trả lời trước, thoát sau 1 giây."""
        if ctx.restart is not None:
            threading.Timer(1.0, ctx.restart).start()
            return {"ok": True, "message": "Ứng dụng quản lý sẽ tự đóng và mở lại sau ít giây."}
        settings = ctx.settings()
        threading.Timer(1.0, bot_process.relaunch_admin, [settings]).start()
        where = "systemd bật lại sau khoảng 5 giây" if bot_process.under_systemd() else "bản mới mở lại sau ít giây"
        return {"ok": True, "message": f"Giao diện đang khởi động lại ({where}). Trang sẽ tự tải lại."}

    @app.get("/api/server")
    def server() -> dict[str, Any]:
        from pylos.gate.side_gate.vps import server_info

        settings = ctx.settings()
        return {**server_info.collect(settings), "bot": bot_process.status_info(settings)}

    # ---------- điều khiển bot trên VPS (proxy tới trang quản lý của VPS) ----------

    @app.get("/api/devices")
    def list_devices() -> dict[str, Any]:
        """Các máy đã đăng nhập Gmail để điều khiển trang này (không bao giờ có khoá)."""
        return {"devices": devices().list()}

    @app.delete("/api/devices/{device_id}")
    def revoke_device(device_id: str) -> dict[str, Any]:
        if not devices().revoke(device_id):
            raise HTTPException(404, "Không có máy này")
        return {"ok": True}

    @app.post("/api/remote-login/start")
    async def remote_login_start() -> JSONResponse:
        """Kết nối VPS bằng Gmail, bước 1: nhờ VPS xin mã đăng nhập Google."""
        try:
            data = await remote_server.json_request(ctx.settings(), "POST", "auth/google/start", auth=False, timeout=20)
        except remote_server.RemoteError as exc:
            return _error(502, f"{exc} (VPS cần đặt ADMIN_GOOGLE_CLIENT_ID, ADMIN_GOOGLE_CLIENT_SECRET và ADMIN_EMAIL.)"
                          if "502" in str(exc) else str(exc))
        return JSONResponse({"code": data.get("code"), "url": data.get("url"), "expiresIn": data.get("expiresIn", 600)},
                            headers=SECURITY_HEADERS)

    @app.post("/api/remote-login/poll")
    async def remote_login_poll(body: dict[str, Any] = Body(...)) -> JSONResponse:
        """Bước 2: hỏi VPS đã duyệt chưa; được thì lưu khoá thiết bị vào settings.env (không trả xuống trang)."""
        import socket

        code = str(body.get("code") or "")
        if not re.fullmatch(r"[0-9a-f]{32}", code):
            return _error(400, "Mã không hợp lệ")
        settings = ctx.settings()
        try:
            data = await remote_server.json_request(settings, "POST", "auth/google/poll", auth=False, timeout=20,
                                                    json={"code": code, "device": f"ZaloBot trên {socket.gethostname()}"})
        except remote_server.RemoteError as exc:
            return _error(502, str(exc))
        if data.get("status") != "ok":
            return JSONResponse({k: data.get(k) for k in ("status", "message") if k in data}, headers=SECURITY_HEADERS)
        token = str(data.get("token") or "")
        if not token:
            return _error(502, "VPS không trả về khoá.")
        settings_file.update(ctx.env_path, settings_file.validate(ctx.env_path, {"REMOTE_ADMIN_TOKEN": token}, ctx.base_dir))
        log.info("Đã kết nối VPS %s bằng Gmail %s", settings.remote_url, data.get("email"))
        return JSONResponse({"status": "ok", "email": data.get("email")}, headers=SECURITY_HEADERS)

    @app.delete("/api/remote-login")
    def remote_logout() -> dict[str, Any]:
        """Ngắt kết nối VPS ở máy này (xoá khoá khỏi settings.env)."""
        settings_file.update(ctx.env_path, {"REMOTE_ADMIN_TOKEN": ""})
        return {"ok": True}

    @app.get("/api/remote-status")
    async def remote_status() -> dict[str, Any]:
        """Đã cấu hình VPS chưa và có kết nối được không (trang dùng để hiện công tắc Máy này | VPS)."""
        import time

        settings = ctx.settings()
        out: dict[str, Any] = {"configured": remote_server.configured(settings), "url": settings.remote_url,
                               "ok": False, "latency_ms": None, "error": None, "auth_failed": False}
        if not out["configured"]:
            return out
        started = time.monotonic()
        try:
            data = await remote_server.json_request(settings, "GET", "status", timeout=10)
        except remote_server.RemoteError as exc:
            out["error"] = str(exc)
            out["auth_failed"] = "từ chối mã truy cập" in str(exc)
            return out
        out.update(ok=True, latency_ms=int((time.monotonic() - started) * 1000),
                   running=bool(data.get("running")), standby=data.get("standby"))
        return out

    @app.api_route("/api/remote/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def remote_proxy(path: str, request: Request):
        if remote_server.blocked(path):
            return _error(403, "Không điều khiển phần này của VPS từ xa được. Hãy mở trang quản lý ngay trên VPS.")
        settings = ctx.settings()
        params = dict(request.query_params)
        try:
            if path == "logs/stream":
                body = await remote_server.stream(settings, path, params)
                return StreamingResponse(body, media_type="text/plain; charset=utf-8", headers=SECURITY_HEADERS)
            reply = await remote_server.request(settings, request.method, path, params=params, content=await request.body(),
                                                headers=dict(request.headers))
        except remote_server.RemoteError as exc:
            return _error(502, str(exc))
        return Response(reply.body, status_code=reply.status, media_type=reply.content_type, headers=SECURITY_HEADERS)

    # ---------- chuyển bot giữa máy này và VPS ----------

    @app.post("/api/handover/standby")
    def handover_standby(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        """Đặt cờ chờ (máy này không được chạy bot) rồi tắt bot. Đặt cờ trước để không ai bật lại trong lúc đó."""
        settings = ctx.settings()
        bot_process.set_standby(settings, str(body.get("reason") or "Bot đang chạy ở máy khác."))
        result = bot_process.stop(settings, bot_process.BOT)
        return {"ok": result.ok, "message": result.message, "running": bot_process.is_running(settings, bot_process.BOT)}

    @app.delete("/api/handover/standby")
    def handover_clear_standby() -> dict[str, Any]:
        bot_process.clear_standby(ctx.settings())
        return {"ok": True}

    @app.get("/api/handover/export")
    def handover_export() -> FileResponse:
        import shutil
        import tempfile

        settings = ctx.settings()
        folder = Path(tempfile.mkdtemp(prefix="handover-"))
        dest = folder / "bundle.zip"
        handover.export_bundle(settings, dest)
        return FileResponse(dest, media_type="application/zip", filename="bundle.zip",
                            background=BackgroundTask(shutil.rmtree, folder, ignore_errors=True))

    @app.post("/api/handover/import")
    async def handover_import(request: Request) -> JSONResponse:
        import shutil
        import tempfile

        settings = ctx.settings()
        if bot_process.is_running(settings, bot_process.BOT):
            return _error(409, "Bot đang chạy ở máy nhận. Hãy tắt bot trước khi nhận dữ liệu.")
        folder = Path(tempfile.mkdtemp(prefix="handover-"))
        try:
            dest = folder / "bundle.zip"
            size = 0
            with open(dest, "wb") as out:
                async for chunk in request.stream():
                    size += len(chunk)
                    if size > handover.MAX_TOTAL_BYTES:
                        return _error(413, "Gói dữ liệu quá lớn.")
                    out.write(chunk)
            try:
                manifest = await asyncio.to_thread(handover.import_bundle, settings, dest)
            except handover.HandoverError as exc:
                return _error(400, str(exc))
        finally:
            shutil.rmtree(folder, ignore_errors=True)
        return JSONResponse({"ok": True, "files": manifest.get("files"), "origin": manifest.get("origin")},
                            headers=SECURITY_HEADERS)

    @app.post("/api/handover")
    def handover_start(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        """Chỉ có ý nghĩa ở máy local (có mã truy cập VPS): chuyển bot sang VPS hoặc về máy này."""
        try:
            job = handover_job.start(ctx.settings, str(body.get("to") or ""))
        except handover_job.JobError as exc:
            raise HTTPException(400, str(exc)) from None
        return job.public()

    @app.get("/api/handover/job")
    def handover_progress() -> dict[str, Any]:
        job = handover_job.current()
        return job.public() if job else {"state": "idle", "steps": [], "message": "", "to": ""}

    # ---------- nhóm ----------

    def _groups(settings: Settings) -> GroupStore:
        return GroupStore(settings.data_dir / GROUP_SETTINGS_FILE)

    @app.get("/api/groups")
    def list_groups() -> dict[str, Any]:
        settings = ctx.settings()
        store = _groups(settings)
        groups = {g.chat_id: g for g in store.all()}
        activity = ActivityStore(settings.data_dir / CHAT_ACTIVITY_FILE).all()
        rows = []
        for chat_id in set(groups) | set(activity):
            g = groups.get(chat_id)
            seen = activity.get(chat_id) or {}
            chat_type = str(seen.get("type") or ("GROUP" if g else "?"))
            rows.append({
                "chat_id": chat_id,
                "type": chat_type,
                "label": g.label if g else "",
                "allowed": store.is_allowed(chat_id, settings.allow_all_chats),
                "blocked": bool(g and g.blocked),
                "mode": g.mode if g else "default",
                "model_mode": g.model_mode if g else MODEL_FLEXIBLE,
                "active_model": ActiveModelStore(settings.huts_dir).get(chat_id),
                "leaders": list(g.leaders) if g else [],
                "leaders_all": bool(g and g.leaders_all),
                "teams": [{"name": t["name"], "members": len(t["members"])} for t in g.teams.values()] if g else [],
                "last_seen": seen.get("last_seen"),
                "last_name": seen.get("last_name", ""),
                "owner_private": chat_type == "PRIVATE" and chat_id == settings.owner_zalo_id,
            })
        rows.sort(key=lambda r: -(r["last_seen"] or 0))
        return {"groups": rows, "modes": list(MODES), "model_modes": list(MODEL_MODES),
                "model_shift": settings.model_shift, "allow_all": settings.allow_all_chats}

    @app.patch("/api/groups/{chat_id}")
    def update_group(chat_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        settings = ctx.settings()
        store = _groups(settings)
        if not chat_id or len(chat_id) > 120:
            raise HTTPException(400, "chat_id không hợp lệ")
        if "allowed" in body:
            store.set_allowed(chat_id, bool(body["allowed"]))
        if "mode" in body:
            if body["mode"] not in MODES:
                raise HTTPException(400, "Chế độ phải là all hoặc default")
            store.set_mode(chat_id, body["mode"])
        if "model_mode" in body:
            if body["model_mode"] not in MODEL_MODES:
                raise HTTPException(400, "Chế độ model phải là flexible hoặc fixed")
            store.set_model_mode(chat_id, body["model_mode"])
        if "label" in body:
            store.set_label(chat_id, str(body["label"]))
        state = store.get(chat_id)
        return {"chat_id": chat_id, "allowed": state.allowed, "mode": state.mode, "model_mode": state.model_mode,
                "label": state.label}

    @app.delete("/api/groups/{chat_id}/history")
    def clear_history(chat_id: str) -> dict[str, Any]:
        HistoryStore(ctx.settings().huts_dir).clear(chat_id)
        return {"ok": True}

    @app.get("/api/history/{chat_id}")
    def history(chat_id: str, n: int = 100) -> dict[str, Any]:
        settings = ctx.settings()
        if not settings.admin_show_history:
            raise HTTPException(403, "Trang Hội thoại đang tắt (ADMIN_SHOW_HISTORY=false).")
        records = HistoryStore(settings.huts_dir).recent(chat_id, max(1, min(n, 500)))
        return {"chat_id": chat_id, "messages": [
            {"role": r.get("role"), "name": r.get("name", ""), "text": r.get("text", ""), "t": r.get("t")}
            for r in records
        ]}

    @app.get("/api/memorydata/{chat_id}")
    def memorydata(chat_id: str, n: int = 200) -> dict[str, Any]:
        """Mọi tin của hội thoại kèm kết quả bộ lọc (khác /api/history: chỉ session)."""
        settings = ctx.settings()
        if not settings.admin_show_history:
            raise HTTPException(403, "Trang Hội thoại đang tắt (ADMIN_SHOW_HISTORY=false).")
        store = MemoryDataStore(settings.huts_dir)
        records = store.recent(chat_id, max(1, min(n, 2000)))
        return {"chat_id": chat_id, "summary": store.summary(chat_id), "messages": [
            {"role": r.get("role"), "name": r.get("name", ""), "text": r.get("text", ""), "t": r.get("t"),
             "type": r.get("type", "text"), "filter": r.get("filter")}
            for r in records
        ]}

    @app.get("/api/long_term_memory/{chat_id}")
    def long_term_memory(chat_id: str) -> dict[str, Any]:
        """Các file trí nhớ .md của một cuộc trò chuyện (chỉ xem), nguyên văn như trên đĩa."""
        settings = ctx.settings()
        if not settings.admin_show_history:
            raise HTTPException(403, "Trang Hội thoại đang tắt (ADMIN_SHOW_HISTORY=false).")
        folder = LongTermMemory(settings.huts_dir).folder(chat_id)
        files = []
        for path in sorted(folder.glob("*.md")) if safe_name(chat_id) == chat_id else []:
            try:
                files.append({"name": path.name, "text": path.read_text(encoding="utf-8", errors="replace"),
                              "t": int(path.stat().st_mtime * 1000)})
            except OSError as exc:
                log.warning("Không đọc được file trí nhớ %s: %s", path, exc)
        return {"chat_id": chat_id, "files": files}

    # ---------- lời gửi cho Gemini (trace) ----------

    def _trace_hut(chat_id: str) -> Path:
        settings = ctx.settings()
        if not settings.admin_show_history:
            raise HTTPException(403, "Trang Phiên Gemini đang tắt (ADMIN_SHOW_HISTORY=false).")
        name = safe_name(chat_id)
        hut = settings.huts_dir / name
        if name != chat_id or not hut.is_dir():  # chỉ đọc túp lều có thật
            raise HTTPException(404, "Không có cuộc trò chuyện này")
        return hut

    def _private_name(seen: dict[str, Any]) -> str:
        """Chat riêng: tên người nhắn; nhóm thì tên lưu lại là người nhắn cuối, không phải tên nhóm."""
        return "" if str(seen.get("type", "")).upper() == "GROUP" else str(seen.get("last_name") or "")

    @app.get("/api/trace")
    def trace_chats() -> dict[str, Any]:
        """Các cuộc trò chuyện có trace, kèm tên nhóm nếu biết."""
        settings = ctx.settings()
        if not settings.admin_show_history:
            raise HTTPException(403, "Trang Phiên Gemini đang tắt (ADMIN_SHOW_HISTORY=false).")
        groups = GroupStore(settings.data_dir / GROUP_SETTINGS_FILE, settings.allowed_chat_ids)
        activity = ActivityStore(settings.data_dir / CHAT_ACTIVITY_FILE).all()
        chats = []
        if settings.huts_dir.is_dir():
            for hut in settings.huts_dir.iterdir():
                days = call_trace.trace_days_of(hut) if hut.is_dir() else []
                if days:
                    label = "Nhóm agent" if hut.name == ROOM_ID else (
                        groups.get(hut.name).label or _private_name(activity.get(hut.name) or {}))
                    newest = (hut / call_trace.trace_name(call_trace.trace_day(f"gemini_trace_{days[0]}.jsonl"))).stat()
                    chats.append({"chat_id": hut.name, "label": label, "days": days, "last": newest.st_mtime})
        chats.sort(key=lambda c: c["last"], reverse=True)
        return {"enabled": settings.gemini_trace, "chats": chats}

    @app.get("/api/trace/{chat_id}")
    def trace_list(chat_id: str, date: str = "", n: int = 200) -> dict[str, Any]:
        hut = _trace_hut(chat_id)
        days = call_trace.trace_days_of(hut)
        day = date if date in days else (days[0] if days else "")
        entries = call_trace.read_day(hut, day) if day else []
        first = max(0, len(entries) - max(1, min(n, 1000)))

        def last_text(parts: list[dict[str, Any]]) -> str:
            text = " ".join(str(p.get("text") or (p.get("call") and f"gọi {p['call']}") or "") for p in parts)
            return text.strip()[:160]

        return {"chat_id": chat_id, "date": day, "days": days, "total": len(entries), "calls": [
            {"id": i, **{k: e.get(k) for k in ("t", "kind", "model", "thinking", "ms", "tokens", "input_tokens",
                                               "thinking_tokens", "output_tokens", "msg_id", "message", "error")},
             "output": last_text(e.get("output") or [])}
            for i, e in enumerate(entries[first:], first)
        ]}

    @app.get("/api/trace/{chat_id}/{day}/{index}")
    def trace_detail(chat_id: str, day: str, index: int) -> dict[str, Any]:
        hut = _trace_hut(chat_id)
        entries = call_trace.read_day(hut, day)
        if not 0 <= index < len(entries):
            raise HTTPException(404, "Không có lần gọi này")
        entry = entries[index]
        return {**entry, "system": call_trace.read_system(hut, str(entry.get("system_sha") or ""))}

    projects_api.register(app, ctx)  # trang Dự án và chạy thử
    agents_api.register(app, ctx)  # trang Agent và Nhóm agent
    agent_life_api.register(app, ctx)  # khoá, lịch, trí nhớ, tính cách tự phát triển của từng agent

    # ---------- chỉ dẫn (workspace .md) ----------

    def _workspace_files(settings: Settings) -> dict[str, Path]:
        """id -> file được xem/sửa: SYSTEM, MEMORY, rồi mọi .md trong workspace của bot (main/...), bot lọc
        (filter/...) và từng agent khác (agents/<id>/...).

        Đường dẫn chỉ lấy từ danh sách này, không ghép từ dữ liệu người gửi lên."""
        files = {name: (settings.system_file if name == "SYSTEM" else settings.workspace_dir / file)
                 for name, file in WORKSPACE_FILES.items()}
        known = {p.resolve() for p in files.values()}
        roots = [("main", settings.workspace_dir), ("filter", settings.filter_workspace_dir)]
        registry = AgentRegistry(settings)
        for agent in registry.all():
            if not agent.main:
                root = registry.workspace(agent.id)
                roots.append((f"agents/{agent.id}", root))
        for bot, root in roots:
            if bot.startswith("agents/"):
                files[f"{bot}/{SOUL_FILE}"] = root / SOUL_FILE  # chưa có file thì vẫn tạo được từ trang Agent
                known.add((root / SOUL_FILE).resolve())
            if not root.is_dir():
                continue
            for path in sorted(root.rglob("*"), key=lambda p: p.relative_to(root).as_posix().lower()):
                rel = path.relative_to(root)
                if (path.suffix.lower() != ".md" or not path.is_file() or any(part.startswith(".") for part in rel.parts)
                        or path.resolve() in known or not path.resolve().is_relative_to(root.resolve())):
                    continue
                files[f"{bot}/{rel.as_posix()}"] = path
        return files

    def _workspace_path(settings: Settings, name: str) -> Path:
        path = _workspace_files(settings).get(name)
        if path is None:
            raise HTTPException(404, "Không có file này trong workspace")
        return path

    @app.get("/api/workspace")
    def list_workspace() -> dict[str, Any]:
        return {"files": list(_workspace_files(ctx.settings()))}

    @app.get("/api/workspace/{name:path}")
    def read_workspace(name: str) -> dict[str, Any]:
        settings = ctx.settings()
        path = _workspace_path(settings, name)
        try:
            return {"name": name, "content": path.read_text(encoding="utf-8"), "updated_at": int(path.stat().st_mtime * 1000)}
        except FileNotFoundError:
            return {"name": name, "content": "", "updated_at": None}

    @app.put("/api/workspace/{name:path}")
    def write_workspace(name: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        settings = ctx.settings()
        path = _workspace_path(settings, name)
        content = body.get("content")
        if not isinstance(content, str) or len(content) > MAX_WORKSPACE_CHARS:
            raise HTTPException(400, "Nội dung không hợp lệ hoặc quá dài")
        if path.is_file():
            backup_dir = settings.workspace_dir / ".backup"  # sao lưu luôn ở workspace, kể cả khi sửa SYSTEM.md ở hàng rào
            slot = name.replace("/", "__").removesuffix(".md")
            atomic_write_text(backup_dir / f"{slot}-{now_vn():%Y%m%d-%H%M%S}.md", path.read_text(encoding="utf-8"))
            for old in sorted(backup_dir.glob(f"{glob.escape(slot)}-*.md"))[:-20]:
                old.unlink(missing_ok=True)
        atomic_write_text(path, content.replace("\r\n", "\n"))
        return {"ok": True, "updated_at": int(path.stat().st_mtime * 1000)}

    # ---------- cài đặt ----------

    @app.get("/api/settings")
    def read_settings() -> dict[str, Any]:
        values = settings_file.read_values(ctx.env_path)
        settings = ctx.settings()
        defaults = {
            "GEMINI_MODEL": settings.gemini_model, "BOT_TRIGGERS": ",".join(settings.bot_triggers),
            "RECEIVE_MODE": settings.receive_mode, "LOG_LEVEL": settings.log_level,
            "ADMIN_SHOW_HISTORY": "true" if settings.admin_show_history else "false",
            "GEMINI_TRACE": "true" if settings.gemini_trace else "false",
            "TRACE_DAYS": str(settings.trace_days),
            "LONG_TERM_MEMORY": "true" if settings.long_term_memory else "false",
            "LONG_TERM_MEMORY_CHARS": str(settings.long_term_memory_chars),
            "ALLOW_ALL_CHATS": "true" if settings.allow_all_chats else "false",
            "SCHEDULE_OWNER_ONLY": "true",
            "BOT_NAMES": ",".join(settings.bot_names),
            "FILTER_AI": "true" if settings.filter_ai else "false",
            "MODEL_RETRY_MINUTES": str(settings.model_retry_minutes),
            "FILTER_MODEL": settings.filter_model or settings.gemini_model,
            "FILTER_CONTEXT_LINES": str(settings.filter_context_lines),
            "MEMORYDATA_KEEP": str(settings.memorydata_keep),
            "MEMORY_SUMMARY_WORDS": str(settings.memory_summary_words),
            "EVALUATE_MESSAGES": str(settings.evaluate_messages),
            "ASSIGN_ALLOWED": settings.assign_allowed,
            "MEDIA_INPUT": "true" if settings.media_input else "false",
            "MEDIA_MAX_MB_PHOTO": str(settings.media_max_mb_photo),
            "MEDIA_MAX_MB_AUDIO": str(settings.media_max_mb_audio),
            "MEDIA_MAX_MB_VIDEO": str(settings.media_max_mb_video),
            "MEDIA_INLINE_MAX_MB": str(settings.media_inline_max_mb),
            "MEDIA_UPLOAD_TIMEOUT": str(settings.media_upload_timeout),
            "MEDIA_KEEP_HOURS": str(settings.media_keep_hours),
            "MEDIA_FOLLOWUP_TURNS": str(settings.media_followup_turns),
            "MEDIA_FOLLOWUP_MINUTES": str(settings.media_followup_minutes),
            "USER_MEDIA_PER_HOUR": str(settings.user_media_per_hour),
            "WEB_TOOLS": "true" if settings.web_tools else "false",
            "WEB_SEARCH": "true" if settings.web_search else "false",
            "WEB_SEARCH_PROVIDER": settings.web_search_provider,
            "WEB_SEARCH_PER_DAY": str(settings.web_search_per_day),
            "WEB_MAX_CHARS": str(settings.web_max_chars),
            "WEB_FETCH_TIMEOUT": str(settings.web_fetch_timeout),
        }
        return {
            "fields": [
                {"key": f.key, "label": f.label, "help": f.help, "kind": f.kind, "choices": list(f.choices),
                 "group": f.group, "value": values.get(f.key) or defaults.get(f.key, "")}
                for f in settings_file.FIELDS
            ],
            "secrets": [{"key": k, "label": label, "set": bool(values.get(k))} for k, label in settings_file.SECRETS.items()],
        }

    @app.put("/api/settings")
    def write_settings(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        changes = body.get("values")
        if not isinstance(changes, dict) or not changes:
            raise HTTPException(400, "Không có gì để lưu")
        unknown = set(changes) - settings_file.FIELD_KEYS
        if unknown:
            raise HTTPException(400, f"Không được sửa: {', '.join(sorted(unknown))}")
        cleaned = settings_file.validate(ctx.env_path, {k: str(v) for k, v in changes.items()}, ctx.base_dir)
        settings_file.update(ctx.env_path, cleaned)
        return {"ok": True, "message": "Đã lưu. Khởi động lại bot để áp dụng."}

    @app.put("/api/secrets/{key}")
    def write_secret(key: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        if key not in settings_file.SECRETS:
            raise HTTPException(404, "Không có khóa này")
        value = body.get("value")
        if not isinstance(value, str) or not value.strip():
            raise HTTPException(400, "Giá trị trống")
        cleaned = settings_file.validate(ctx.env_path, {key: value}, ctx.base_dir)
        settings_file.update(ctx.env_path, cleaned)
        return {"ok": True, "set": True, "message": f"Đã đặt {key}. Khởi động lại bot để áp dụng."}

    # ---------- cập nhật (chạy từ mã nguồn) ----------

    @app.post("/api/update")
    def update_app() -> dict[str, Any]:
        from pylos.lobby.dispatch.updater import auto_update

        reason = auto_update.unavailable_reason()
        if reason:
            return {"ok": False, "message": reason}
        settings = ctx.settings()
        if settings.bot_supervisor == "systemd" and os.name != "nt":
            # VPS: code do pylos-update (git pull + khởi động lại service) lo; chỉ nhờ nó chạy ngay.
            result = bot_process.run_update_service()
            return {"ok": result.ok, "message": "Đã nhờ VPS cập nhật, khoảng một phút sau sẽ có code mới."
                    if result.ok else result.message}
        if bot_process.gui_running(settings):
            # Ứng dụng quản lý tự cập nhật, khởi động lại bot và mở lại chính nó (có thể đang chứa trang này).
            atomic_write_text(settings.system_dir / UPDATE_REQUEST, "1")
            return {"ok": True, "message": "Đang cập nhật. Ứng dụng sẽ tự đóng và mở lại sau ít giây."}
        try:
            result = auto_update.update()
        except auto_update.UpdateError as exc:
            return {"ok": False, "message": f"Cập nhật lỗi: {exc}"}
        (settings.system_dir / PENDING_UPDATES_FILE).unlink(missing_ok=True)
        message = result.message
        if result.changed:
            if bot_process.is_running(settings, bot_process.BOT):
                message += "\n" + bot_process.restart(settings, bot_process.BOT).message
            message += "\nBấm Khởi động lại giao diện (trang Máy chủ) để dùng giao diện mới."
        return {"ok": True, "message": message}

    @app.get("/api/rollback")
    def rollback_status() -> dict[str, Any]:
        from pylos.lobby.dispatch.updater import auto_update

        system_dir = ctx.settings().system_dir
        return {"last_good": auto_update.last_good(system_dir), "held": auto_update.hold_state(system_dir)}

    @app.post("/api/rollback")
    def rollback_app(body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        """Quay về bản tốt (hoặc `{"resume": true}` để nhận code mới). Dùng khi một bản cập nhật làm bot không lên."""
        from pylos.lobby.dispatch.updater import auto_update

        settings = ctx.settings()
        try:
            result = (auto_update.resume if body.get("resume") else auto_update.rollback)(settings.system_dir)
        except auto_update.UpdateError as exc:
            return {"ok": False, "message": str(exc)}
        message = result.message
        if result.changed and bot_process.is_running(settings, bot_process.BOT):
            message += "\n" + bot_process.restart(settings, bot_process.BOT).message
        if result.changed and settings.bot_supervisor == "systemd" and os.name != "nt":
            # systemd (Restart=on-failure) dựng lại giao diện bằng code vừa quay về.
            threading.Timer(2.0, os._exit, args=(1,)).start()
            message += "\nGiao diện sẽ tự khởi động lại sau vài giây."
        return {"ok": True, "changed": result.changed, "message": message}

    # ---------- đăng nhập acc Zalo cá nhân bằng mã QR ----------

    qr: dict[str, Any] = {"login": None}

    def qr_payload() -> dict[str, Any]:
        login = qr["login"]
        settings = ctx.settings()
        session = {"exists": settings.zalo_session_file.is_file(), "personal": settings.personal}
        if session["exists"]:
            try:
                saved = json.loads(settings.zalo_session_file.read_text(encoding="utf-8"))
                session.update(display_name=str(saved.get("display_name") or ""), saved_at=saved.get("saved_at"))
            except (OSError, ValueError, AttributeError):
                pass
        if login is None:
            return {"state": "idle", "session": session}
        st = login.status
        return {"state": st.state, "message": st.message, "display_name": st.display_name,
                "image": st.image if st.state == "waiting_scan" else "", "session": session}

    @app.get("/api/zalo-login")
    def zalo_login_status() -> dict[str, Any]:
        return qr_payload()

    @app.post("/api/zalo-login/start")
    def zalo_login_start() -> dict[str, Any]:
        try:
            from pylos.gate.main_gate.zalo import qr_login
        except ImportError:
            raise HTTPException(400, "Thiếu thư viện. Cài bằng: pip install -e \".[personal]\"") from None
        current = qr["login"]
        if current is not None and current.status.state not in qr_login.FINISHED:
            return qr_payload()
        settings = ctx.settings()
        login = qr["login"] = qr_login.QrLogin()

        def work() -> None:
            try:
                session = login.run()
            except qr_login.QrLoginError:
                return  # trạng thái lỗi/hết hạn/huỷ đã được ghi vào login.status
            except Exception as exc:  # noqa: BLE001
                log.exception("Đăng nhập QR lỗi")
                login.report(qr_login.ERROR, f"Lỗi không mong đợi: {exc}")
                return
            try:
                qr_login.apply_session(session, settings.zalo_session_file, ctx.env_path)
                message = login.status.message + " Đã bật chế độ acc cá nhân (RECEIVE_MODE=personal)."
                fresh = ctx.settings()
                if bot_process.is_running(fresh):
                    message += " " + bot_process.restart(fresh).message
                else:
                    message += " Bấm Bật bot ở trang Tổng quan."
                login.report(qr_login.SUCCESS, message, display_name=session.display_name)
                log.info("Đã đăng nhập acc Zalo cá nhân %s bằng QR", session.display_name)
            except Exception as exc:  # noqa: BLE001
                log.exception("Lưu phiên Zalo lỗi")
                login.report(qr_login.ERROR, f"Đăng nhập được nhưng lưu phiên lỗi: {exc}")

        threading.Thread(target=work, name="zalo-qr-login", daemon=True).start()
        return qr_payload()

    @app.post("/api/zalo-login/cancel")
    def zalo_login_cancel() -> dict[str, Any]:
        if qr["login"] is not None:
            qr["login"].cancel()
        return qr_payload()

    # ---------- log ----------

    def _log_path(settings: Settings, source: str) -> Path:
        service = {"bot": bot_process.BOT, "admin": bot_process.ADMIN}.get(source)
        if service is None:
            raise HTTPException(404, "Nguồn log phải là bot hoặc admin")
        return settings.log_dir / service.log_file

    @app.get("/api/logs")
    def logs(source: str = "bot", n: int = 200, level: str = "") -> dict[str, Any]:
        path = _log_path(ctx.settings(), source)
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except FileNotFoundError:
            return {"entries": []}
        entries: list[dict[str, str]] = []
        for line in lines[-5000:]:
            match = _LOG_LINE.match(line)
            if match or not entries:
                entries.append({"level": match.group(1) if match else "INFO", "text": line})
            else:
                entries[-1]["text"] += "\n" + line  # dòng tiếp theo của traceback
        level = level.upper()
        if level in LOG_LEVELS:
            minimum = LOG_LEVELS.index(level)
            entries = [e for e in entries if LOG_LEVELS.index(e["level"]) >= minimum]
        return {"entries": entries[-max(1, min(n, 2000)):]}

    @app.get("/api/logs/stream")
    async def stream_logs(request: Request, source: str = "bot") -> StreamingResponse:
        path = _log_path(ctx.settings(), source)

        async def tail():
            position = path.stat().st_size if path.is_file() else 0
            idle = 0.0
            while not await request.is_disconnected():
                size = path.stat().st_size if path.is_file() else 0
                if size < position:  # file vừa được xoay vòng
                    position = 0
                if size > position:
                    with open(path, "rb") as fh:
                        fh.seek(position)
                        chunk = fh.read(size - position)
                    position = size
                    idle = 0.0
                    yield chunk.decode("utf-8", errors="replace")
                elif idle >= 15:
                    idle = 0.0
                    yield "\n"  # giữ kết nối
                await asyncio.sleep(0.7)
                idle += 0.7

        return StreamingResponse(tail(), media_type="text/plain; charset=utf-8")

    # ---------- tin lỗi ----------

    def _failed(settings: Settings) -> FailedStore:
        return FailedStore(settings.data_dir / FAILED_REPLIES_FILE)

    @app.get("/api/failed")
    def failed() -> dict[str, Any]:
        return {"items": _failed(ctx.settings()).pending()}

    @app.post("/api/failed/{failed_id}/{action}")
    async def failed_action(failed_id: str, action: str) -> dict[str, Any]:
        settings = ctx.settings()
        store = _failed(settings)
        item = next((r for r in store.pending() if r["id"] == failed_id), None)
        if item is None:
            raise HTTPException(404, "Không tìm thấy tin này (có thể đã xử lý)")
        if action == "dismiss":
            store.mark_done(failed_id, "dismissed")
            return {"ok": True, "message": "Đã bỏ qua."}
        if action != "retry":
            raise HTTPException(404, "Không có thao tác này")
        if settings.personal:
            return {"ok": False, "message": "Chế độ acc Zalo cá nhân chưa hỗ trợ gửi lại từ giao diện."}
        settings.require(zalo=True, gemini=False)
        client = ZaloClient(settings.zalo_bot_token)
        try:
            for chunk in split_message(str(item.get("text", ""))):
                await client.send_message(str(item["chat_id"]), chunk)
        except ZaloError as exc:
            return {"ok": False, "message": f"Gửi lại thất bại: {exc}"}
        finally:
            await client.aclose()
        store.mark_done(failed_id, "resent")
        return {"ok": True, "message": "Đã gửi lại."}

    # ---------- chat thử & tool ----------

    @app.post("/api/playground")
    async def playground(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        settings = ctx.settings()
        messages = body.get("messages")
        if not isinstance(messages, list) or not messages or len(messages) > 40:
            raise HTTPException(400, "Danh sách tin không hợp lệ")
        turns = []
        for m in messages:
            text = str((m or {}).get("text", ""))[:4000]
            role = "model" if (m or {}).get("role") == "model" else "user"
            turns.append(Turn(role, text, "" if role == "model" else str((m or {}).get("name") or "Bạn")[:40]))
        tools = discover()
        if settings.gemini_api_key:
            agent: Any = GeminiAgent(
                settings.gemini_api_key, settings.gemini_model, tools,
                max_tool_rounds=settings.max_tool_rounds, max_output_tokens=settings.max_output_tokens,
                timeout_seconds=settings.llm_timeout_seconds, thinking_level=settings.thinking_level,
                fallback_models=settings.fallback_models, model_retry_minutes=settings.model_retry_minutes,
                media_inline_max_mb=settings.media_inline_max_mb,
                media_upload_timeout=settings.media_upload_timeout,
                model_calls=ModelCalls(settings_lookup(settings)),
            )
        else:
            agent = EchoAgent()
        system = PromptBuilder(settings.workspace_dir, settings.system_file).build(is_group=bool(body.get("is_group")), tool_names=tools.names())
        ctx_tool = ToolContext("admin-playground", settings.owner_zalo_id or "admin", "Chủ bot", is_owner=True, can_assign=True)
        try:
            reply = await agent.reply(system, turns, ctx_tool)
        except Exception as exc:  # noqa: BLE001 - báo lỗi Gemini cho người dùng
            log.exception("Chat thử lỗi")
            return {"ok": False, "reply": "", "tokens": 0, "message": f"Gemini lỗi: {type(exc).__name__}: {exc}"}
        # Token là chi phí thật nên vẫn tính vào hạn mức ngày, nhưng không ghi vào lịch sử nhóm nào.
        UsageStore(settings.data_dir / TOKEN_USAGE_FILE).add(reply.tokens)
        StatsStore(settings.data_dir / DAILY_STATS_FILE).incr("tokens", reply.tokens)
        return {"ok": True, "reply": reply.text, "tokens": reply.tokens, "echo": not settings.gemini_api_key}

    @app.get("/api/tools")
    def tools() -> dict[str, Any]:
        registry = discover()
        return {"tools": [
            {"name": d["name"], "description": d["description"]} for d in registry.declarations()
        ]}

    return app
