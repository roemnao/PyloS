"""Tool ghi_khai_niem: ghi một từ riêng của nhóm vào glossary.md trong trí nhớ dài hạn của túp lều đó."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from pylos.lobby.dispatch.shared.long_term_memory import LongTermMemory, MemoryError_
from pylos.lobby.office.agent_tools import Tool, ToolContext

_enabled = True
MIN_FROM_MESSAGE = 0.5  # ít nhất từng này phần số tiếng trong "nghĩa" phải có trong tin đang trả lời
OLD_MESSAGE = (
    "Chưa ghi: nghĩa này không nằm trong tin bạn đang trả lời. Chỉ ghi điều người đó giải thích ngay trong tin này, "
    "bằng lời của họ; không ghi lại từ các tin cũ."
)


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold()))


def _from_message(meaning: str, message: str) -> bool:
    wanted = _words(meaning)
    return bool(wanted) and len(wanted & _words(message)) / len(wanted) >= MIN_FROM_MESSAGE


def configure(settings: Any) -> None:
    """Gọi lúc dựng bot và mỗi khi đổi cấu hình."""
    global _enabled
    _enabled = bool(settings.long_term_memory)


def _remember(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    if ctx.huts_dir is None:
        return {"error": "Ở đây không có trí nhớ dài hạn."}
    aliases = args.get("cach_viet_khac") or []
    if isinstance(aliases, str):
        aliases = aliases.split(",")
    term = str(args.get("tu") or "")
    meaning = str(args.get("nghia") or "")
    if ctx.message_text is not None and meaning.strip() and not _from_message(meaning, ctx.message_text):
        return {"error": OLD_MESSAGE}
    try:
        added = LongTermMemory(ctx.huts_dir).append_term(
            ctx.chat_id, term, [str(a) for a in aliases], meaning, ctx.user_name)
    except MemoryError_ as exc:
        return {"error": str(exc)}
    return {"ok": f"đã ghi nhớ '{term}'" if added else f"'{term}' đã được ghi đúng nghĩa này từ trước"}


TOOLS = [
    Tool(
        name="ghi_khai_niem",
        description=(
            "Ghi nhớ lâu dài nghĩa của một từ hoặc tên riêng của nhóm này (đơn vị, ban, project, biệt danh, viết tắt). "
            "TỰ GỌI ngay khi tin bạn đang trả lời giải thích một từ đó hoặc đính chính nghĩa đã ghi, không đợi ai nhờ, "
            "kể cả khi họ giải thích theo kiểu kể chuyện hay nói đùa về chuyện của nhóm. Chỉ ghi điều nằm trong CHÍNH TIN "
            "NÀY (hoặc tin nó quote), dùng lời của họ; không ghi từ tin cũ, không ghi điều bạn suy đoán, không ghi lại "
            "từ đã có đúng nghĩa đó, không ghi chuyện riêng tư của ai."
        ),
        handler=_remember,
        parameters={
            "type": "object",
            "properties": {
                "tu": {"type": "string", "description": "Từ chính, ví dụ 'ban công nghệ'."},
                "cach_viet_khac": {"type": "array", "items": {"type": "string"},
                                   "description": "Các cách viết khác cùng chỉ một thứ, ví dụ ['bcn', 'ban']."},
                "nghia": {"type": "string", "description": "Nghĩa, dùng chính lời người giải thích trong tin này, một đến hai câu."},
            },
            "required": ["tu", "nghia"],
        },
        enabled=lambda: _enabled,
    ),
]
