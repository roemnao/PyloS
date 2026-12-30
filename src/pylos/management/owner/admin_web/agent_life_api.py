"""API đời sống riêng của từng agent (trang Agent): khoá riêng, lịch, trí nhớ, phần tính cách tự phát triển.

Giống agents_api: ghi thẳng vào file trong căn hộ, bot tự đọc lại. Khoá chỉ ghi vào được, không bao giờ trả ra: chỉ nói đã đặt hay chưa."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import Body, FastAPI, HTTPException

from pylos.gate.side_gate.vps import bot_process
from pylos.lobby.dispatch.clock.vietnam_time import now_ms
from pylos.lobby.dispatch.registry.agent_registry import AgentProfile, AgentRegistry
from pylos.lobby.dispatch.scheduler import cron_time
from pylos.lobby.dispatch.scheduler.central_clock import request_path
from pylos.lobby.dispatch.scheduler.schedule_book import ScheduleBook, ScheduleError
from pylos.lobby.dispatch.shared.config import Settings
from pylos.lobby.dispatch.shared.text_files import JsonObjectFile
from pylos.lobby.dispatch.shared.userdata_paths import AGENTS_CLOCK_STATE_FILE
from pylos.lobby.office.growth.apartment_store import LINE_CHARS, MAX_LINES, Apartment, weight
from pylos.lobby.office.model_calls.agent_keys import SERVICES, AgentKeys

CHECK_SECONDS = 20
JOB_FIELDS = {"title": str, "when": str, "prompt": str, "enabled": bool, "once": bool}


async def _ask_gemini(key: str, model: str) -> None:
    """Hỏi thông tin model bằng khoá này: không tốn token. Khoá sai thì ném lỗi."""
    from google import genai

    await asyncio.wait_for(genai.Client(api_key=key).aio.models.get(model=model), CHECK_SECONDS)


def _schedule(settings: Settings, agent: AgentProfile, running: bool) -> list[dict[str, Any]]:
    state = JsonObjectFile(settings.system_dir / AGENTS_CLOCK_STATE_FILE).read().get(agent.id)
    rows = state if isinstance(state, dict) else {}
    found = []
    for job in ScheduleBook(AgentRegistry(settings).apartment(agent.id), agent.id).jobs():
        row = rows.get(job.id) if isinstance(rows.get(job.id), dict) else {}
        cron = cron_time.parse(job.when)
        found.append({
            **job.as_dict(), "text": cron.describe(), "next": cron.next_after(now_ms()) if job.enabled and agent.enabled and agent.autonomy else 0,
            "doing": running and bool(row.get("doing")), "waiting": str(row.get("waiting") or "") if running else "",
            "ended": int(row.get("ended") or 0), "ok": bool(row.get("ok", True)), "result": str(row.get("result") or "")})
    return found


def register(app: FastAPI, ctx: Any) -> None:
    def find(agent_id: str) -> tuple[Settings, AgentProfile]:
        settings = ctx.settings()
        agent = AgentRegistry(settings).get(agent_id)
        if agent is None:
            raise HTTPException(404, "Không có agent này")
        return settings, agent

    def home(settings: Settings, agent: AgentProfile) -> Apartment:
        return Apartment(AgentRegistry(settings).apartment(agent.id))

    def book(settings: Settings, agent: AgentProfile) -> ScheduleBook:
        return ScheduleBook(AgentRegistry(settings).apartment(agent.id), agent.id)

    @app.get("/api/agents/{agent_id}/life")
    def read_life(agent_id: str) -> dict[str, Any]:
        settings, agent = find(agent_id)
        place, running = home(settings, agent), bool(bot_process.is_running(settings))
        progress = place.progress.read()
        versions = place.versions()
        return {
            "running": running, "autonomy": agent.autonomy, "grow": agent.grow, "now": now_ms(),
            "keys": {"set": AgentKeys(settings.agent_keys_file).status(agent.id), "names": SERVICES},
            "schedule": _schedule(settings, agent, running),
            "memory": {
                "long": [{k: i.get(k) for k in ("id", "text", "kind", "met", "importance", "last")}
                         for i in sorted(place.long_items(), key=weight, reverse=True)],
                "short": [{k: n.get(k) for k in ("id", "t", "text", "importance", "count", "source")} for n in reversed(place.notes.read_all())][:60],
                "mistakes": list(reversed(place.mistakes()))[:30],
                "diary": list(reversed(place.diary.tail(20))),
            },
            "growth": {
                "lines": place.growth(), "version": int(versions[-1]["v"]) if versions else 0, "max_lines": MAX_LINES, "line_chars": LINE_CHARS,
                "versions": [{k: v.get(k) for k in ("v", "parent", "t", "by", "reason", "lines", "scores")} for v in reversed(versions[-30:])],
                "trials": list(reversed(place.trials.tail(20))),
                "live": [s for s in progress.get("live") or [] if isinstance(s, dict)][-30:],
            },
        }

    # ---------- khoá riêng ----------

    @app.put("/api/agents/{agent_id}/keys")
    def write_key(agent_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        settings, agent = find(agent_id)
        service, value = body.get("service"), body.get("value")
        if not isinstance(service, str) or not isinstance(value, str):
            raise HTTPException(400, "Thiếu loại khoá hoặc giá trị")
        keys = AgentKeys(settings.agent_keys_file)
        try:
            keys.set(agent.id, service, value)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from None
        return {"set": keys.status(agent.id)}

    @app.post("/api/agents/{agent_id}/keys/check")
    async def check_key(agent_id: str) -> dict[str, Any]:
        settings, agent = find(agent_id)
        key = AgentKeys(settings.agent_keys_file).get(agent.id)
        if not key:
            raise HTTPException(400, "Agent này chưa có khoá Gemini riêng")
        try:
            await _ask_gemini(key, agent.model or settings.gemini_model)
        except Exception as exc:  # noqa: BLE001 - chỉ nói loại lỗi: nội dung lỗi có thể chứa khoá
            code = getattr(exc, "code", None)
            why = ("Google từ chối khoá này" if code in (400, 401, 403) else "khoá này không dùng được model đang chọn" if code == 404
                   else "khoá đã hết hạn mức" if code == 429 else "chưa gọi được Gemini, thử lại sau")
            return {"ok": False, "message": why}
        return {"ok": True, "message": "Khoá dùng được"}

    # ---------- lịch ----------

    def job_fields(body: dict[str, Any]) -> dict[str, Any]:
        found = {k: body[k] for k in JOB_FIELDS if k in body}
        if not found or any(type(v) is not JOB_FIELDS[k] for k, v in found.items()):
            raise HTTPException(400, "Nội dung việc không hợp lệ")
        return found

    @app.post("/api/agents/{agent_id}/schedule")
    def add_job(agent_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        settings, agent = find(agent_id)
        fields = job_fields(body)
        try:
            job = book(settings, agent).add(title=fields.get("title", ""), when=fields.get("when", ""), prompt=fields.get("prompt", ""),
                                            once=fields.get("once", False))
        except ScheduleError as exc:
            raise HTTPException(400, str(exc)) from None
        return {"job": job.as_dict()}

    @app.patch("/api/agents/{agent_id}/schedule/{job_id}")
    def update_job(agent_id: str, job_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        settings, agent = find(agent_id)
        fields = job_fields(body)
        try:
            return {"job": book(settings, agent).update(job_id, fields).as_dict()}
        except ScheduleError as exc:
            raise HTTPException(400, str(exc)) from None
        except KeyError:
            raise HTTPException(404, "Không có việc này") from None

    @app.delete("/api/agents/{agent_id}/schedule/{job_id}")
    def delete_job(agent_id: str, job_id: str) -> dict[str, Any]:
        settings, agent = find(agent_id)
        try:
            book(settings, agent).remove(job_id)
        except ScheduleError as exc:
            raise HTTPException(400, str(exc)) from None
        except KeyError:
            raise HTTPException(404, "Không có việc này") from None
        return {"ok": True}

    @app.post("/api/agents/{agent_id}/schedule/{job_id}/run")
    def run_job(agent_id: str, job_id: str) -> dict[str, Any]:
        settings, agent = find(agent_id)
        job = book(settings, agent).get(job_id)
        if job is None:
            raise HTTPException(404, "Không có việc này")
        if not agent.enabled or not agent.autonomy:
            raise HTTPException(400, "Agent đang tắt hoặc không được sống theo lịch riêng")
        if not bot_process.is_running(settings):
            raise HTTPException(400, "Bot chưa chạy")
        path = request_path(settings.system_dir, agent.id, job.id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
        return {"ok": True}

    # ---------- trí nhớ ----------

    @app.delete("/api/agents/{agent_id}/memory/{item_id}")
    def forget_item(agent_id: str, item_id: str) -> dict[str, Any]:
        settings, agent = find(agent_id)
        if not home(settings, agent).forget(item_id):
            raise HTTPException(404, "Không còn mục này")
        return {"ok": True}

    # ---------- phần tính cách tự phát triển ----------

    @app.put("/api/agents/{agent_id}/growth")
    def write_growth(agent_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        settings, agent = find(agent_id)
        raw = body.get("lines")
        if not isinstance(raw, list) or not all(isinstance(line, str) for line in raw):
            raise HTTPException(400, "Thiếu danh sách dòng")
        lines = [line for line in (" ".join(text.replace("<!--", "").replace("-->", "").split()) for text in raw) if line]
        if len(lines) > MAX_LINES or any(len(line) > LINE_CHARS for line in lines):
            raise HTTPException(400, f"Tối đa {MAX_LINES} dòng, mỗi dòng {LINE_CHARS} ký tự")
        place = home(settings, agent)
        if lines != place.growth():
            place.save_growth(lines, by="owner", reason="chủ sửa ở trang quản lý")
        return {"lines": lines, "version": place.current_version()}

    @app.post("/api/agents/{agent_id}/growth/restore")
    def restore_growth(agent_id: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        settings, agent = find(agent_id)
        version = body.get("v")
        place = home(settings, agent)
        lines = place.lines_of(version) if type(version) is int else None
        if lines is None:
            raise HTTPException(404, "Không có phiên bản này")
        place.save_growth(lines, by="owner", reason=f"chủ quay lại bản {version}")
        return {"lines": lines, "version": place.current_version()}
