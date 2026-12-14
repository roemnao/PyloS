"""Ghi lại mọi lần gọi Gemini để chủ bot xem server đã gửi gì (trang "Phiên Gemini").

huts/<chat_id>/gemini_trace_<dd-mm-yyyy>.jsonl: mỗi lần gọi một dòng JSON.
huts/<chat_id>/gemini_trace_prompts/<sha>.txt: system prompt, lưu một lần cho mỗi nội dung khác nhau.

Đây là log gỡ lỗi, không phải trí nhớ: giữ `TRACE_DAYS` ngày rồi xoá. Ảnh, video, ghi âm không được lưu (chỉ ghi loại
và dung lượng). Chỉ ghi được khi biết đang xử lý chat nào (xem `trace_chat`); không biết thì bỏ qua."""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
from contextvars import ContextVar
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Iterator

from pylos.lobby.dispatch.clock.vietnam_time import now_ms, now_vn
from pylos.lobby.dispatch.shared.data_stores import safe_name

log = logging.getLogger(__name__)

TRACE_PREFIX = "gemini_trace_"
PROMPTS_DIR = "gemini_trace_prompts"
FIELD_CHARS = 100_000  # một đoạn chữ dài nhất được lưu

_chat: ContextVar[str] = ContextVar("trace_chat", default="")
_msg: ContextVar[tuple[str, str]] = ContextVar("trace_msg", default=("", ""))  # (msg_id, "Tên: nội dung")
_kind: ContextVar[str] = ContextVar("trace_kind", default="")


def trace_chat(chat_id: str) -> None:
    """Các lần gọi model từ đây trở đi (trong task này và task con) thuộc chat `chat_id`."""
    _chat.set(chat_id)


def trace_message(msg_id: str = "", label: str = "") -> None:
    """Tin đang xử lý, để trang xem gom lần gọi của bộ lọc và của bot chính vào một khối."""
    _msg.set((msg_id, label[:300]))


@contextlib.contextmanager
def call_kind(kind: str) -> Iterator[None]:
    """Đặt tên loại cho các lần gọi bên trong (ví dụ "profile" thay vì "filter")."""
    token = _kind.set(kind)
    try:
        yield
    finally:
        _kind.reset(token)


def trace_name(day: date) -> str:
    return f"{TRACE_PREFIX}{day:%d-%m-%Y}.jsonl"


def trace_day(name: str) -> date | None:
    if not name.startswith(TRACE_PREFIX) or not name.endswith(".jsonl"):
        return None
    try:
        return datetime.strptime(name[len(TRACE_PREFIX):-len(".jsonl")], "%d-%m-%Y").date()
    except ValueError:
        return None


def is_trace_path(path: Path) -> bool:
    """File trace (không mang theo gói bàn giao)."""
    return trace_day(path.name) is not None or path.parent.name == PROMPTS_DIR


def _cut(text: Any) -> str:
    text = str(text or "")
    return text if len(text) <= FIELD_CHARS else text[:FIELD_CHARS] + f"… (cắt {len(text) - FIELD_CHARS} ký tự)"


def _plain(value: Any) -> Any:
    """Tham số / kết quả tool thành dữ liệu JSON được."""
    try:
        text = json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return _cut(value)
    return json.loads(text) if len(text) <= FIELD_CHARS else _cut(text)


def _part(part: Any) -> dict[str, Any] | None:
    text = getattr(part, "text", None)
    if text:
        return {"text": _cut(text)}
    call = getattr(part, "function_call", None)
    if call is not None:
        return {"call": call.name, "args": _plain(dict(call.args or {}))}
    result = getattr(part, "function_response", None)
    if result is not None:
        return {"result_of": result.name, "result": _plain(result.response)}
    blob = getattr(part, "inline_data", None)
    if blob is not None:
        return {"media": f"{blob.mime_type}, {len(blob.data or b'')} byte"}
    file = getattr(part, "file_data", None)
    if file is not None:
        return {"media": f"{file.mime_type or 'tệp'}: {file.file_uri}"}
    return None


def serialize_contents(contents: Any) -> list[dict[str, Any]]:
    """contents gửi cho Gemini (chuỗi hoặc danh sách types.Content) thành [{"role", "parts": [...]}]."""
    if isinstance(contents, str):
        return [{"role": "user", "parts": [{"text": _cut(contents)}]}]
    out = []
    for content in contents:
        parts = [p for p in map(_part, getattr(content, "parts", None) or []) if p]
        out.append({"role": str(getattr(content, "role", "") or "user"), "parts": parts})
    return out


def _usage(response: Any) -> dict[str, int]:
    """Token Google báo cho một lần gọi. Input gồm cả phần công cụ của Google (vd Google Search) đưa thêm vào."""
    usage = getattr(response, "usage_metadata", None)

    def count(name: str) -> int:
        return int(getattr(usage, name, 0) or 0)

    return {"tokens": count("total_token_count"),
            "input_tokens": count("prompt_token_count") + count("tool_use_prompt_token_count"),
            "thinking_tokens": count("thoughts_token_count"), "output_tokens": count("candidates_token_count")}


def _output(response: Any) -> list[dict[str, Any]]:
    candidates = getattr(response, "candidates", None) or []
    content = getattr(candidates[0], "content", None) if candidates else None
    parts = [p for p in map(_part, getattr(content, "parts", None) or []) if p]
    if parts:
        return parts
    text = getattr(response, "text", None)
    return [{"text": _cut(text)}] if text else []


class CallTrace:
    """`settings()` trả cấu hình hiện hành: huts_dir, gemini_trace, trace_days."""

    def __init__(self, settings: Callable[[], Any], today: Callable[[], date] | None = None) -> None:
        self._settings = settings
        self._today = today or (lambda: now_vn().date())

    def record(self, *, kind: str, model: str, system: str, contents: Any, response: Any = None, thinking: str = "",
               ms: int = 0, error: str = "") -> None:
        """Không bao giờ ném lỗi: ghi trace hỏng không được làm hỏng câu trả lời."""
        try:
            settings = self._settings()
            chat_id = _chat.get()
            if not settings.gemini_trace or not chat_id:
                return
            self._write(settings, chat_id, _kind.get() or kind, model, system, contents, response, thinking, ms, error)
        except Exception:  # noqa: BLE001
            log.warning("Không ghi được trace Gemini", exc_info=True)

    def _write(self, settings: Any, chat_id: str, kind: str, model: str, system: str, contents: Any, response: Any,
               thinking: str, ms: int, error: str) -> None:
        hut = settings.huts_dir / safe_name(chat_id)
        path = hut / trace_name(self._today())
        if not path.exists():
            hut.mkdir(parents=True, exist_ok=True)
            self.prune(hut, settings.trace_days)
        sha = ""
        if system:
            sha = hashlib.sha1(system.encode("utf-8")).hexdigest()[:16]
            prompt = hut / PROMPTS_DIR / f"{sha}.txt"
            if prompt.exists():
                prompt.touch()  # còn dùng: không bị dọn
            else:
                prompt.parent.mkdir(parents=True, exist_ok=True)
                prompt.write_text(_cut(system), encoding="utf-8")
        msg_id, label = _msg.get()
        entry = {
            "t": now_ms(), "kind": kind, "model": model, "thinking": thinking, "ms": ms, "msg_id": msg_id,
            "message": label, "system_sha": sha, "contents": serialize_contents(contents),
            "output": _output(response) if response is not None else [],
            **_usage(response),
            "error": _cut(error),
        }
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")

    def prune(self, hut: Path, days: int) -> None:
        """Xoá trace và prompt cũ hơn `days` ngày (tính cả hôm nay). days <= 0: giữ hết."""
        if days <= 0:
            return
        first = self._today() - timedelta(days=days - 1)
        for path in hut.glob(f"{TRACE_PREFIX}*.jsonl"):
            day = trace_day(path.name)
            if day is not None and day < first:
                path.unlink(missing_ok=True)
        cutoff = now_ms() / 1000 - days * 86400
        for path in (hut / PROMPTS_DIR).glob("*.txt"):
            if path.stat().st_mtime < cutoff:
                path.unlink(missing_ok=True)


# ---------- đọc cho trang quản lý ----------


def trace_days_of(hut: Path) -> list[str]:
    """Ngày (dd-mm-yyyy) có trace, mới trước."""
    days = sorted((d for d in (trace_day(p.name) for p in hut.glob(f"{TRACE_PREFIX}*.jsonl")) if d), reverse=True)
    return [f"{d:%d-%m-%Y}" for d in days]


def read_day(hut: Path, day: str) -> list[dict[str, Any]]:
    """Các lần gọi của một ngày theo thứ tự ghi; chỉ số trong danh sách này là id của lần gọi."""
    wanted = trace_day(f"{TRACE_PREFIX}{day}.jsonl")
    if wanted is None:
        return []
    try:
        lines = (hut / trace_name(wanted)).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
    out = []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict):
            out.append(entry)
    return out


def read_system(hut: Path, sha: str) -> str:
    if not sha.isalnum():
        return ""
    try:
        return (hut / PROMPTS_DIR / f"{sha}.txt").read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""
