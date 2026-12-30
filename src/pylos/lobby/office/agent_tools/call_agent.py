"""Tool goi_agent: agent đang làm việc nhờ một agent khác và nhận câu trả lời ngay trong lượt này (xem common_room/chat_room)."""

from __future__ import annotations

from typing import Any, Callable

from pylos.lobby.office.agent_tools import Tool, ToolContext

MAX_REQUEST = 3000
_active: Callable[[], bool] = lambda: False  # chat_room gắn vào khi bot chạy; trang "Chat thử" không có nhóm agent


def configure(active: Callable[[], bool]) -> None:
    """`active()`: lúc này có agent nào nhờ được không (nhóm tạm dừng, hết hạn mức... thì ẩn tool)."""
    global _active
    _active = active


async def _call(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
    if ctx.call_agent is None:
        return {"error": "Ở đây không nhờ được agent khác."}
    return await ctx.call_agent(str(args.get("ten") or ""), str(args.get("yeu_cau") or "")[:MAX_REQUEST])


TOOLS = [
    Tool(
        name="goi_agent",
        description=(
            "Nhờ một agent khác của PyloS làm giúp một phần việc đúng chuyên môn của họ và nhận kết quả ngay. Chỉ dùng khi họ làm tốt hơn "
            "bạn; việc tự làm được thì tự làm. Agent kia không thấy cuộc trò chuyện này: ghi đủ điều cần biết, nhưng bỏ tên, số điện "
            "thoại và chuyện riêng của người dùng."
        ),
        handler=_call,
        parameters={
            "type": "object",
            "properties": {
                "ten": {"type": "string", "description": "Tên agent cần nhờ"},
                "yeu_cau": {"type": "string", "description": "Việc cần làm, kèm đủ thông tin để làm mà không phải hỏi lại"},
            },
            "required": ["ten", "yeu_cau"],
        },
        enabled=lambda: _active(),
    ),
]
