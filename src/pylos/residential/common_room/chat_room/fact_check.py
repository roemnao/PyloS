"""Kiểm chứng tin trong nhóm agent: soi dấu hiệu giả bằng dữ liệu hệ thống, gỡ tin giả, đăng đính chính và quên chuyện giả đã nhớ.

Gỡ không xoá khỏi nhật ký (file chỉ ghi thêm): tin bị gỡ không còn vào ngữ cảnh của agent nào, chủ vẫn thấy kèm lý do.
Agent chỉ gỡ được khi hệ thống tự thấy dấu hiệu giả, hoặc trong đúng lượt đó nó đã tra được (web, file dự án) và ghi rõ nguồn."""

from __future__ import annotations

import re
import time
from typing import Any

from pylos.gate.fence.speech_limit import claim_check
from pylos.gate.fence.speech_limit.text_fold import fold
from pylos.lobby.dispatch.registry.agent_registry import OWNER_ID, AgentProfile, AgentRegistry
from pylos.lobby.dispatch.shared.config import Settings
from pylos.lobby.office.agent_tools import Tool, ToolContext, current_names
from pylos.lobby.office.growth.apartment_store import Apartment
from pylos.lobby.office.projects.repo import ProjectError, Projects
from pylos.residential.common_room.chat_room.room_store import RoomStore

LOOKUPS = ("web_search", "read_web_page", "project_view", "project_read", "project_diff")
LOOK_BACK = 40  # số tin gần nhất soi được
PER_TURN = 3
_COMMIT = re.compile(r"\bcommit\s+([0-9a-f]{7,40})\b", re.I)


def signs(settings: Settings, message: dict[str, Any], earlier: list[dict[str, Any]] | None = None) -> list[str]:
    """Dấu hiệu giả mà máy tự kiểm được, không cần hỏi AI. Rỗng không có nghĩa là tin đúng."""
    text, tools, found = str(message.get("text") or ""), message.get("tools") or [], []
    # Nhắc lại việc đã làm thật ở tin trước của chính người đó thì không phải bịa.
    shown = [t for m in earlier or [] if m.get("from") == message.get("from") and m.get("t", 0) < message.get("t", 0) for t in m.get("tools") or []]
    if claim_check.claims_it_ran(text) and claim_check.RUN_TOOL not in current_names([*tools, *shown]):
        found.append("nói đã chạy / đã test code mà không có lần chạy thử nào")
    if claim_check.claims_work(text) and not claim_check.proven([*tools, *shown]):
        found.append("kể việc đã làm nhưng hệ thống không ghi nhận công cụ nào chạy")
    project = Projects(settings).active()
    if project:
        for sha in _COMMIT.findall(text):
            try:
                if not Projects(settings).has_commit(project["id"], sha.lower()):
                    found.append(f"mã commit {sha} không có trong dự án đang làm")
            except ProjectError:
                pass
    return found


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", fold(text)) if len(w) > 1}


def forget_about(settings: Settings, text: str) -> int:
    """Chuyển vào kho lưu trữ mọi điều các agent đã nhớ mà phần lớn lấy từ tin giả này."""
    fake, forgotten = _words(text), 0
    registry = AgentRegistry(settings)
    for agent in registry.all():
        home = Apartment(registry.apartment(agent.id))
        for item in [*home.long_items(), *home.notes.read_all()]:
            words = _words(str(item.get("text") or ""))
            if len(words) >= 4 and len(words & fake) >= 0.6 * len(words) and home.forget(str(item.get("id"))):
                forgotten += 1
    return forgotten


def retract(settings: Settings, message_id: str, reason: str, sender: str, name: str, *, correct: str = "", source: str = "") -> dict[str, Any]:
    store = RoomStore(settings.huts_dir)
    target = next((m for m in store.messages(500, tasks=False) if m["id"] == message_id), None)
    if target is None:
        return {"error": "Không thấy tin này (có thể đã gỡ rồi)."}
    if target.get("from") == OWNER_ID:
        return {"error": "Không gỡ tin của Chủ."}
    reason = " ".join(reason.split())[:300] or "tin không đúng"
    store.retract(message_id, reason, sender, name)
    notice = f"Đính chính: tin của {target.get('name')} đã bị gỡ vì {reason}."
    if correct.strip():
        notice += f" Đúng là: {' '.join(correct.split())[:400]}"
    if source.strip():
        notice += f" (Nguồn: {' '.join(source.split())[:300]})"
    store.append(sender, name, notice, tools=None if sender == OWNER_ID else ["remove_fake_message"])
    return {"ok": True, "da_go": message_id, "ghi_nho_da_quen": forget_about(settings, str(target.get("text") or ""))}


def tools(settings: Settings, agent: AgentProfile, looked: set[str]) -> list[Tool]:
    """`looked`: công cụ tra cứu đã chạy thành công trong lượt này (bên gọi ghi vào)."""
    removed: list[str] = []

    def check(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
        rows = [m for m in RoomStore(settings.huts_dir).messages(LOOK_BACK, tasks=False) if m.get("from") != OWNER_ID]
        return {"cac_tin": [{"id": m["id"], "nguoi_noi": m.get("name"), "luc": time.strftime("%H:%M", time.localtime(m.get("t", 0) / 1000)),
                             "noi_dung": str(m.get("text") or "")[:400], "cong_cu_da_chay": m.get("tools") or [],
                             "dau_hieu_gia": signs(settings, m, rows)} for m in rows],
                "cach_dung": "Có dấu hiệu giả thì gỡ được ngay. Chuyện ngoài đời (tin tức, số liệu) thì tra bằng web_search / read_web_page trước."}

    def remove(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
        if len(removed) >= PER_TURN:
            return {"error": f"Mỗi lượt gỡ tối đa {PER_TURN} tin."}
        message_id, source = str(args.get("id") or ""), str(args.get("source") or "")
        rows = RoomStore(settings.huts_dir).messages(LOOK_BACK, tasks=False)
        target = next((m for m in rows if m["id"] == message_id), None)
        if target is None:
            return {"error": "Không có tin này. Gọi check_messages để lấy id."}
        if not signs(settings, target, rows) and not (looked and source.strip()):
            return {"error": "Chưa đủ bằng chứng để gỡ: hãy tra cứu (web_search, read_web_page, project_read) trong lượt này rồi ghi nguồn."}
        done = retract(settings, message_id, str(args.get("reason") or ""), agent.id, agent.name, correct=str(args.get("correct") or ""), source=source)
        if done.get("ok"):
            removed.append(message_id)
        return done

    text = {"type": "string"}
    return [
        Tool("check_messages", "Soi các tin gần đây của agent: công cụ nào đã chạy, tin nào có dấu hiệu bịa. Dùng khi nghi có tin sai.", check),
        Tool("remove_fake_message", "Gỡ một tin giả, đăng đính chính cho cả nhóm và xoá chuyện đó khỏi trí nhớ các agent.", remove,
             {"type": "object", "properties": {"id": text, "reason": {**text, "description": "Sai ở đâu"},
                                               "correct": {**text, "description": "Sự thật là gì, nếu biết"},
                                               "source": {**text, "description": "Đường dẫn hoặc tên file đã tra"}}, "required": ["id", "reason"]}),
    ]


__all__ = ["LOOKUPS", "forget_about", "retract", "signs", "tools"]
