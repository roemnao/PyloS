"""API quản lý agent và nhóm chat của họ (trang Agent, trang Nhóm agent).

Trang quản lý và bot là hai tiến trình, nói chuyện qua file: ở đây ghi sổ agent, cài đặt nhóm và tin của chủ; bot tự đọc lại
trong vòng một giây. Trạng thái (ai đang chờ nói, token hôm nay, quyết định của điều phối viên) do bot ghi, ở đây chỉ đọc.
Nhân cách (SOUL.md) sửa qua /api/workspace/agents/<id>/<file>.md.
"""

from __future__ import annotations

import base64
from typing import Any

from fastapi import Body, FastAPI, HTTPException

from pylos.gate.fence.speech_limit.room_coordinator import called_agents
from pylos.gate.side_gate.vps import bot_process
from pylos.lobby.dispatch.clock.vietnam_time import now_ms, today_vn
from pylos.lobby.dispatch.registry.agent_registry import (
    MAX_AGENTS, MAX_DAILY_TOKENS, OWNER_ID, ROOM_TOOLS, SOUL_FILE, AgentRegistry, RegistryError)
from pylos.lobby.dispatch.shared.config import THINKING_LEVELS, Settings
from pylos.lobby.dispatch.shared.text_files import JsonObjectFile
from pylos.lobby.dispatch.shared.userdata_paths import AGENTS_ROOM_STATE_FILE
from pylos.lobby.office.model_calls.agent_keys import AgentKeys
from pylos.residential.common_room.chat_room import fact_check, room_media, room_settings
from pylos.residential.common_room.chat_room.room_store import CLEAR, RoomStore

MAX_MESSAGE = 2000
FIELDS = ("name", "role", "aliases", "model", "thinking", "tools", "autonomy", "grow", "daily_tokens")
KINDS = {"enabled": bool, "autonomy": bool, "grow": bool, "daily_tokens": int}  # trường khác: chuỗi


def _state(settings: Settings) -> dict[str, Any]:
    """Trạng thái bot ghi lần cuối. Bot không chạy thì không còn ai đang nói hay đang chờ; qua ngày mới thì số token về 0."""
    state = JsonObjectFile(settings.system_dir / AGENTS_ROOM_STATE_FILE).read()
    running = bool(bot_process.is_running(settings))
    if not running:
        state = {**state, "status": "stopped", "speaking": [], "resting": {}, "pending": [], "social_due": 0}
    if state.get("day") != today_vn():
        state = {**state, "used": {}}
    used = {k: v for k, v in (state.get("used") or {}).items() if isinstance(v, dict)}
    return {
        "running": running, "status": str(state.get("status") or "starting"), "speaking": list(state["speaking"]) if isinstance(state.get("speaking"), list) else [],
        "resting": state["resting"] if isinstance(state.get("resting"), dict) else {},
        "pending": state.get("pending") or [], "social_due": int(state.get("social_due") or 0), "hour": int(state.get("hour") or 0),
        "used": used, "decisions": state.get("decisions") or [],
        "tokens": sum(int(v.get("tokens") or 0) - int(v.get("own") or 0) for v in used.values()),  # chỉ phần dùng khoá chung
    }


def _fields(body: dict[str, Any], names: tuple[str, ...]) -> dict[str, Any]:
    """Chỉ lấy các trường được sửa, đúng kiểu."""
    found: dict[str, Any] = {}
    for name in names:
        if name not in body:
            continue
        value = body[name]
        if name in ("aliases", "tools"):
            ok = isinstance(value, list) and len(value) <= 20 and all(isinstance(v, str) for v in value)
        else:
            ok = type(value) is KINDS.get(name, str) and (name != "daily_tokens" or 0 <= value <= MAX_DAILY_TOKENS)
        if not ok:
            raise HTTPException(400, f"Trường {name} không hợp lệ")
        found[name] = value
    return found


def register(app: FastAPI, ctx: Any) -> None:
    """`ctx`: AdminContext (đọc lại settings ở mỗi yêu cầu)."""

    @app.get("/api/agents")
    def list_agents() -> dict[str, Any]:
        settings = ctx.settings()
        state, keys = _state(settings), AgentKeys(settings.agent_keys_file)
        waiting = {str(p.get("agent")) for p in state["pending"] if isinstance(p, dict)}
        return {
            "agents": [{
                **a.as_dict(), "soul": f"main/{SOUL_FILE}" if a.main else f"agents/{a.id}/{SOUL_FILE}",
                "today": state["used"].get(a.id) or {}, "speaking": a.id in state["speaking"], "waiting": a.id in waiting,
                "resting": str(state["resting"].get(a.id) or ""), "own_key": keys.status(a.id)["gemini"],
            } for a in AgentRegistry(settings).all()],
            "tools": list(ROOM_TOOLS), "thinking_levels": list(THINKING_LEVELS), "default_model": settings.gemini_model,
            "max": MAX_AGENTS, "running": state["running"],
        }

    @app.post("/api/agents")
    def create_agent(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        fields = _fields(body, (*FIELDS, "soul"))
        if len(fields.get("soul", "")) > 50_000:
            raise HTTPException(400, "Nhân cách quá dài")
        try:
            registry, life = AgentRegistry(ctx.settings()), {k: fields.pop(k) for k in ("autonomy", "grow", "daily_tokens") if k in fields}
            made = registry.create(**{"name": "", **fields})
            return {"agent": (registry.update(made.id, life) if life else made).as_dict()}
        except RegistryError as exc:
            raise HTTPException(400, str(exc)) from None

    @app.patch("/api/agents/{agent_id}")
    def update_agent(agent_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        fields = _fields(body, (*FIELDS, "enabled"))
        if not fields:
            raise HTTPException(400, "Không có gì để sửa")
        try:
            return {"agent": AgentRegistry(ctx.settings()).update(agent_id, fields).as_dict()}
        except RegistryError as exc:
            raise HTTPException(400, str(exc)) from None
        except KeyError:
            raise HTTPException(404, "Không có agent này") from None

    @app.delete("/api/agents/{agent_id}")
    def delete_agent(agent_id: str) -> dict[str, Any]:
        settings = ctx.settings()
        try:
            AgentRegistry(settings).remove(agent_id)
            AgentKeys(settings.agent_keys_file).forget(agent_id)
        except RegistryError as exc:
            raise HTTPException(400, str(exc)) from None
        except KeyError:
            raise HTTPException(404, "Không có agent này") from None
        return {"ok": True}

    # ---------- nhóm chat ----------

    @app.get("/api/room")
    def read_room(n: int = 150) -> dict[str, Any]:
        settings = ctx.settings()
        # Việc giao nhau có thể trích lời người dùng Zalo: ẩn cùng công tắc với trang Hội thoại.
        messages = RoomStore(settings.huts_dir).messages(max(1, min(n, 500)), tasks=settings.admin_show_history, retracted=True)
        return {
            "messages": messages, "state": _state(settings), "settings": room_settings.load(settings).as_dict(),
            "ranges": {k: list(v) for k, v in room_settings.RANGES.items()},
            "agents": [{"id": a.id, "name": a.name, "enabled": a.enabled} for a in AgentRegistry(settings).all()], "now": now_ms(),
        }

    @app.post("/api/room/messages")
    def post_message(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        text, picture = body.get("text"), body.get("image") or ""
        if picture and isinstance(text, str) and not text.strip():
            text = "(gửi một ảnh)"
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_MESSAGE:
            raise HTTPException(400, f"Tin phải có nội dung và không quá {MAX_MESSAGE} ký tự")
        settings = ctx.settings()
        to = called_agents(text, AgentRegistry(settings).active(), OWNER_ID)
        try:
            image = room_media.save_image(settings.huts_dir, str(picture)) if picture else ""
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        return {"message": RoomStore(settings.huts_dir).append(OWNER_ID, "Chủ", text.strip(), to=to, image=image)}

    @app.get("/api/room/images/{name}")
    def read_image(name: str) -> dict[str, Any]:
        """Trả data URL: thẻ <img> không gửi được mã truy cập, và đi qua được cả cầu nối tới VPS."""
        path = room_media.image_path(ctx.settings().huts_dir, name)
        if path is None:
            raise HTTPException(404, "Không còn ảnh này")
        return {"data": f"data:{room_media.mime_of(path)};base64,{base64.b64encode(path.read_bytes()).decode()}"}

    @app.get("/api/room/looks")
    def read_looks() -> dict[str, Any]:
        return {"looks": room_media.looks(ctx.settings().huts_dir)}

    @app.put("/api/room/looks/{who}")
    def write_look(who: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        settings = ctx.settings()
        if who != OWNER_ID and who not in {a.id for a in AgentRegistry(settings).all()}:
            raise HTTPException(404, "Không có người này")
        try:
            return {"look": room_media.set_look(settings.huts_dir, who, color=body.get("color"), avatar=body.get("avatar"))}
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None

    @app.post("/api/room/messages/{message_id}/retract")
    def retract_message(message_id: str) -> dict[str, Any]:
        done = fact_check.retract(ctx.settings(), message_id, "Chủ xác định là không đúng", OWNER_ID, "Chủ")
        if "error" in done:
            raise HTTPException(400, done["error"])
        return done

    @app.delete("/api/room/messages")
    def clear_room() -> dict[str, Any]:
        RoomStore(ctx.settings().huts_dir).append(OWNER_ID, "Chủ", "", kind=CLEAR)
        return {"ok": True}

    @app.put("/api/room/settings")
    def write_room_settings(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        for name, value in body.items():
            kind = bool if name == "paused" else int
            if name != "paused" and name not in room_settings.RANGES:
                raise HTTPException(400, f"Không có cài đặt {name}")
            if type(value) is not kind:
                raise HTTPException(400, f"Cài đặt {name} không hợp lệ")
        if not body:
            raise HTTPException(400, "Không có gì để lưu")
        return {"settings": room_settings.save(ctx.settings(), body).as_dict()}
