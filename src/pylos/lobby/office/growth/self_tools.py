"""Công cụ agent dùng cho chính mình: ghi nhớ, tự đặt lịch, nhắn vào nhóm. Dựng riêng cho từng agent nên không agent nào đụng được của ai.

Chỉ có trong nhóm agent và trong việc theo lịch, không nằm trong thư mục agent_tools: người dùng Zalo không gọi được."""

from __future__ import annotations

from typing import Any, Callable

from pylos.lobby.dispatch.scheduler import cron_time
from pylos.lobby.dispatch.scheduler.schedule_book import SELF, ScheduleBook, ScheduleError
from pylos.lobby.office.agent_tools import Tool

NOTE, SCHEDULE, POST = "ghi_nho", "lich_cua_toi", "nhan_nhom"
NAMES = (NOTE, SCHEDULE, POST)


def _params(required: tuple[str, ...], **properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": list(required)}


def note_tool(remember: Callable[[str, int], Any]) -> Tool:
    def run(args: dict[str, Any], _: Any) -> dict[str, Any]:
        try:
            importance = int(args.get("quan_trong") or 4)
        except (TypeError, ValueError):
            importance = 4
        return {"ok": True} if remember(str(args.get("noi_dung") or ""), importance) else {"error": "Không có gì để nhớ."}

    return Tool(NOTE, "Ghi một điều vào trí nhớ của riêng bạn: điều mới biết, bài học, sở thích hay quan điểm của bạn. Chỉ ghi điều còn dùng về sau. "
                      "Không ghi tên hay chuyện riêng của người dùng.", run,
                _params(("noi_dung",), noi_dung={"type": "string", "description": "Một câu tự đứng được"},
                        quan_trong={"type": "integer", "description": "1-10; 7 trở lên thì nhớ lâu dài ngay"}))


def schedule_tool(book: ScheduleBook) -> Tool:
    def show() -> list[dict[str, Any]]:
        return [{"ma": j.id, "ten": j.title, "luc": cron_time.parse(j.when).describe(), "bat": j.enabled, "tu_dat": j.by == SELF}
                for j in book.jobs()]

    def run(args: dict[str, Any], _: Any) -> dict[str, Any]:
        action, job_id = str(args.get("viec") or "xem").strip().lower(), str(args.get("ma") or "")
        try:
            if action in ("them", "thêm"):
                job = book.add(title=str(args.get("ten") or ""), when=str(args.get("luc") or ""), prompt=str(args.get("noi_dung") or ""),
                               by=SELF, once=bool(args.get("mot_lan")))
                return {"ok": True, "ma": job.id, "luc": cron_time.parse(job.when).describe()}
            if action in ("sua", "sửa"):
                book.update(job_id, {"title": args.get("ten"), "when": args.get("luc"), "prompt": args.get("noi_dung")}, by=SELF)
            elif action in ("xoa", "xoá", "xóa"):
                book.remove(job_id, by=SELF)
        except ScheduleError as exc:
            return {"error": str(exc)}
        except KeyError:
            return {"error": "Không có việc nào mang mã này."}
        return {"lich": show()}

    return Tool(SCHEDULE, "Xem hoặc tự đặt lịch cho chính bạn; đồng hồ trung tâm sẽ gọi bạn dậy đúng giờ (giờ Việt Nam) để làm việc đó.", run,
                _params(("viec",), viec={"type": "string", "enum": ["xem", "them", "sua", "xoa"]},
                        ma={"type": "string", "description": "Mã việc, khi sửa hoặc xoá"}, ten={"type": "string"},
                        luc={"type": "string", "description": "cron 5 phần (phút giờ ngày tháng thứ), hoặc \"9:30\", \"mỗi 4 giờ\""},
                        noi_dung={"type": "string", "description": "Lời dặn chính mình: tới giờ thì làm gì"},
                        mot_lan={"type": "boolean", "description": "true: chạy một lần rồi thôi"}))


def post_tool(post: Callable[[str], dict[str, Any]]) -> Tool:
    return Tool(POST, "Nhắn một tin vào nhóm chat của các agent. Chỉ dùng khi có điều đáng cho người khác biết; muốn ai trả lời thì gọi @Tên.",
                lambda args, _: post(str(args.get("noi_dung") or "")),
                _params(("noi_dung",), noi_dung={"type": "string", "description": "Tin nhắn, văn bản thuần"}))


__all__ = ["NAMES", "NOTE", "POST", "SCHEDULE", "note_tool", "post_tool", "schedule_tool"]
