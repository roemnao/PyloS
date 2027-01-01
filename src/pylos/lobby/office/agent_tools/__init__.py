"""Registry công cụ cho agent.

Thêm tool mới: tạo một file .py trong thư mục này (tên không bắt đầu bằng "_")
và khai báo biến TOOLS = [Tool(...), ...]. Không cần sửa vòng lặp agent.
Xem _example.py để có mẫu.
"""

from __future__ import annotations

import importlib
import importlib.util
import inspect
import logging
import pkgutil
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Awaitable, Callable

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class OutgoingImage:
    """Ảnh bot vừa tạo, chờ gửi kèm câu trả lời (tool create_image thêm vào ToolContext.outbox)."""
    path: Path
    caption: str = ""


@dataclass(frozen=True)
class OutgoingFile:
    """Tệp tài liệu bot vừa tạo / sửa, chờ gửi kèm câu trả lời (tool create_document, edit_document)."""
    path: Path
    caption: str = ""


@dataclass(frozen=True)
class ToolContext:
    chat_id: str
    user_id: str
    user_name: str
    is_owner: bool
    data_dir: Path | None = None  # thư mục data/ (cài đặt và thống kê chung)
    huts_dir: Path | None = None  # thư mục huts/ (cho tool đọc memorydata của chính túp lều của hội thoại này)
    # Thông tin về tin đang xử lý, cho tool giao lịch biết giao cho ai:
    is_group: bool = False
    chat_name: str = ""
    message_id: str | None = None
    # Chữ của tin đang trả lời (kèm tin nó quote, trừ câu của bot). None: không kiểm được (tin thoại, ảnh).
    message_text: str | None = None
    mentions: tuple[str, ...] = ()  # ID những người được @tag thật trong tin
    members: dict[str, str] = field(default_factory=dict)  # {uid: tên} thành viên nhóm
    self_id: str = ""  # ID acc bot (không tự giao lịch cho mình)
    can_assign: bool = False  # leader hoặc owner: được giao lịch cho người khác (basic chỉ thêm lịch cho chính mình)
    role: str = "basic"  # basic | leader | owner (core/roles.py)
    teams: dict[str, list[str]] = field(default_factory=dict)  # {tên đội đã fold: [uid]} của nhóm này
    # Tìm web bằng Gemini (Bot gắn vào, đã đếm giới hạn ngày). None: không tìm được (tool web_search báo lỗi).
    web_search: Callable[[str], Awaitable[dict[str, Any]]] | None = None
    # Gemini xem video YouTube (url, câu hỏi) -> {"summary"} hoặc {"error"}. None: chỉ lấy tiêu đề video.
    video_reader: Callable[[str, str], Awaitable[dict[str, Any]]] | None = None
    # Nhờ agent khác (tên, yêu cầu) -> {"agent", "answer"} hoặc {"error"}. None: lượt này không nhờ được (tool ask_agent).
    call_agent: Callable[[str, str], Awaitable[dict[str, Any]]] | None = None
    # Ảnh tool tạo ra trong lượt này; Bot gửi vào chat sau khi model trả lời (list nên thêm được dù dataclass frozen).
    outbox: list[OutgoingImage | OutgoingFile] = field(default_factory=list)


Handler = Callable[[dict[str, Any], ToolContext], Any | Awaitable[Any]]


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    handler: Handler
    # JSON Schema cho tham số, ví dụ {"type": "object", "properties": {...}, "required": [...]}
    parameters: dict[str, Any] = field(default_factory=lambda: {"type": "object", "properties": {}})
    # Tool ghi/xóa hoặc nhạy cảm: chỉ chủ bot được gọi, kiểm tra ở đây chứ không tin lời model.
    owner_only: bool = False
    # Trả False thì tool bị ẩn khỏi model (cờ bật/tắt trong cài đặt). None: luôn bật.
    enabled: Callable[[], bool] | None = None

    @property
    def active(self) -> bool:
        return self.enabled is None or bool(self.enabled())


# Tên tiếng Việt trước đây -> tên hiện tại. Dữ liệu trên máy (danh sách tool của agent, nhãn trong nhật ký nhóm, SOUL.md chủ tự viết)
# vẫn còn tên cũ nên chỗ nào đọc tên tool từ dữ liệu hay từ model đều đi qua `current_names`. Không xoá bảng này.
OLD_NAMES: dict[str, tuple[str, ...]] = {
    "tim_web": ("web_search",), "doc_trang_web": ("read_web_page",), "goi_agent": ("ask_agent",), "tao_anh": ("create_image",),
    "ds_tai_lieu": ("list_documents",), "doc_tai_lieu": ("read_document",), "tao_tai_lieu": ("create_document",),
    "sua_tai_lieu": ("edit_document",), "ghi_khai_niem": ("save_term",), "doc_memorydata": ("read_chat_history",),
    "ghi_nho": ("remember",), "nhan_nhom": ("post_to_group",), "lich_cua_toi": ("my_schedule", "my_events"),
    "du_an_xem": ("project_view",), "du_an_doc": ("project_read",), "du_an_ghi": ("project_write",), "du_an_sua": ("project_edit",),
    "du_an_xoa": ("project_delete",), "du_an_so_sanh": ("project_diff",), "du_an_gop": ("project_merge",),
    "du_an_chay_thu": ("project_play_test",), "du_an_gui_pr": ("project_open_pr",), "du_an_dong_bo": ("project_sync",),
    "kiem_tra_tin": ("check_messages",), "go_tin_gia": ("remove_fake_message",),
    "them_lich_hen": ("add_appointment",), "them_viec": ("add_task",), "xem_lich": ("view_agenda",), "danh_sach_viec": ("list_tasks",),
    "xong_viec": ("complete_task",), "giao_lich": ("assign_event",), "sua_lich": ("update_event",), "huy_lich": ("cancel_event",),
    "lich_da_giao": ("assigned_events",),
}


def current_names(names: Any) -> list[str]:
    """Đổi tên tool cũ sang tên hiện tại (giữ nguyên hậu tố " (lỗi)" của nhãn trong nhật ký)."""
    found: list[str] = []
    for name in names or ():
        base, mark, rest = str(name).partition(" ")
        found.extend(new + mark + rest for new in OLD_NAMES.get(base, (base,)))
    return found


class ToolRegistry:
    def __init__(self, tools: list[Tool] | None = None) -> None:
        self._tools: dict[str, Tool] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool trùng tên: {tool.name}")
        self._tools[tool.name] = tool

    def __len__(self) -> int:
        return len(self._tools)

    def names(self) -> list[str]:
        return [name for name, tool in self._tools.items() if tool.active]

    def only(self, names: tuple[str, ...]) -> ToolRegistry:
        """Bộ tool chỉ gồm các tên này: agent trong nhóm chỉ được dùng tool chủ cho phép."""
        wanted = set(current_names(names))
        return ToolRegistry([tool for name, tool in self._tools.items() if name in wanted])

    def watch(self, names: tuple[str, ...], seen: set[str]) -> ToolRegistry:
        """Bản sao của bộ tool: tool nào trong `names` chạy không lỗi thì ghi tên vào `seen`."""
        def watched(tool: Tool) -> Tool:
            async def handler(args: dict[str, Any], ctx: ToolContext) -> Any:
                result = tool.handler(args, ctx)
                if inspect.isawaitable(result):
                    result = await result
                if not (isinstance(result, dict) and "error" in result):
                    seen.add(tool.name)
                return result
            return replace(tool, handler=handler)

        return ToolRegistry([watched(t) if t.name in names else t for t in self._tools.values()])

    def declarations(self) -> list[dict[str, Any]]:
        return [
            {"name": t.name, "description": t.description, "parameters_json_schema": t.parameters}
            for t in self._tools.values()
            if t.active
        ]

    async def call(self, name: str, args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
        """Luôn trả về dict để đưa lại cho model; lỗi cũng được báo cho model thay vì làm sập."""
        tool = self._tools.get(name) or next((self._tools[n] for n in current_names([name]) if n in self._tools), None)
        if tool is None or not tool.active:
            return {"error": f"Không có tool tên {name}"}
        if tool.owner_only and not ctx.is_owner:
            return {"error": "Chỉ chủ bot được dùng tool này."}
        try:
            result = tool.handler(args, ctx)
            if inspect.isawaitable(result):
                result = await result
        except Exception as exc:  # noqa: BLE001 - lỗi tool trả về cho model
            log.exception("Tool %s lỗi", name)
            return {"error": f"{type(exc).__name__}: {exc}"}
        return result if isinstance(result, dict) else {"result": result}


def _load_external(directory: Path, registry: ToolRegistry) -> None:
    """Nạp tool người dùng tự viết trong src/pylos/lobby/office/agent_tools/custom/ (cả khi chạy exe, vì trong exe không thêm file .py được)."""
    for path in sorted(directory.glob("*.py")):
        if path.name.startswith("_"):
            continue
        name = f"bot_user_tools.{path.stem}"
        try:
            spec = importlib.util.spec_from_file_location(name, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
            for tool in getattr(module, "TOOLS", []):
                registry.register(tool)
        except Exception:  # noqa: BLE001 - một tool hỏng không được làm sập bot
            log.exception("Không nạp được tool %s", path)


def discover(external_dir: Path | None = None) -> ToolRegistry:
    """Nạp mọi module có biến TOOLS: trong package này, và trong src/pylos/lobby/office/agent_tools/custom/."""
    registry = ToolRegistry()
    for module_info in pkgutil.iter_modules(__path__):
        if module_info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{__name__}.{module_info.name}")
        for tool in getattr(module, "TOOLS", []):
            registry.register(tool)
    if external_dir is None:
        from pylos.lobby.dispatch.shared.config import APP_HOME
        from pylos.lobby.dispatch.shared.userdata_paths import TOOLS_REL

        external_dir = APP_HOME / TOOLS_REL
    if external_dir.is_dir():
        _load_external(external_dir, registry)
    if len(registry):
        log.info("Đã nạp tool: %s", ", ".join(registry.names()))
    return registry
