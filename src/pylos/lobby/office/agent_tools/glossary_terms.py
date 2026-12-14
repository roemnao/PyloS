"""Tool ghi_khai_niem: ghi một từ riêng của nhóm vào glossary.md trong trí nhớ dài hạn của túp lều đó."""

from __future__ import annotations

from typing import Any

from pylos.lobby.dispatch.shared.long_term_memory import LongTermMemory, MemoryError_
from pylos.lobby.office.agent_tools import Tool, ToolContext

_enabled = True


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
    try:
        added = LongTermMemory(ctx.huts_dir).append_term(
            ctx.chat_id, term, [str(a) for a in aliases], str(args.get("nghia") or ""), ctx.user_name)
    except MemoryError_ as exc:
        return {"error": str(exc)}
    return {"ok": f"đã ghi nhớ '{term}'" if added else f"'{term}' đã được ghi đúng nghĩa này từ trước"}


TOOLS = [
    Tool(
        name="ghi_khai_niem",
        description=(
            "Ghi nhớ lâu dài nghĩa của một từ hoặc tên riêng của nhóm này (đơn vị, ban, project, biệt danh, viết tắt). "
            "Chỉ gọi khi người dùng VỪA GIẢI THÍCH từ đó hoặc đính chính nghĩa đã ghi; chỉ ghi đúng điều họ nói, "
            "không ghi điều bạn suy đoán, không ghi chuyện riêng tư của ai."
        ),
        handler=_remember,
        parameters={
            "type": "object",
            "properties": {
                "tu": {"type": "string", "description": "Từ chính, ví dụ 'ban công nghệ'."},
                "cach_viet_khac": {"type": "array", "items": {"type": "string"},
                                   "description": "Các cách viết khác cùng chỉ một thứ, ví dụ ['bcn', 'ban']."},
                "nghia": {"type": "string", "description": "Nghĩa, theo lời người giải thích, một đến hai câu."},
            },
            "required": ["tu", "nghia"],
        },
        enabled=lambda: _enabled,
    ),
]
