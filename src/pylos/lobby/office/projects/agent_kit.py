"""Công cụ dự án cho agent trong nhóm nội bộ. Chỉ có khi chủ bật một dự án "đang làm", và chỉ chạm được dự án đó.

Không khai báo trong agent_tools (TOOLS): người dùng Zalo không bao giờ gọi được các công cụ này."""

from __future__ import annotations

import asyncio
import subprocess
from typing import Any, Callable

from pylos.lobby.dispatch.registry.agent_registry import AgentProfile
from pylos.lobby.dispatch.shared.config import Settings
from pylos.lobby.office.agent_tools import Tool, ToolContext
from pylos.lobby.office.projects import github, play_test
from pylos.lobby.office.projects.repo import MAIN, ProjectError, Projects

READ_CHARS = 16_000
PROJECT_ROUNDS = 10  # số vòng gọi công cụ trong một lượt làm dự án
PROJECT_OUTPUT_TOKENS = 8192  # một file code phải viết trọn trong một lần gọi

NOTE = """## Dự án đang làm: {name}

Yêu cầu của chủ: {brief}

Đây là việc thật, trên kho git thật. Dùng công cụ du_an_* để làm; nói mà không ghi file thì coi như chưa làm.
- Mở đầu bằng du_an_xem. Chưa có KE_HOACH.md thì viết: chia việc nhỏ, ai làm, trạng thái. Việc xong thì cập nhật file đó.
- Mỗi việc một nhánh, tên dạng {me}/ten-viec. Ghi file là tự commit. File dài thì ghi nhiều lần bằng them_cuoi, sửa nhỏ thì dùng du_an_sua.
- Làm xong: {finish}
- Kiểm code bằng du_an_chay_thu (mở trên màn hình điện thoại, chạm thử, báo lỗi JavaScript). Chỉ nói "đã chạy thử" khi công cụ này vừa chạy; còn chơi có hay không thì chủ thử.
- Trang web: file chính là index.html ở gốc, chỉ dùng CSS/JS trong dự án (không CDN, không mạng), không dùng localStorage, chơi được trên điện thoại.
- Báo trong nhóm ngắn gọn: file nào, nhánh nào, mã commit. Không dán code vào tin nhắn. Hết việc thì im lặng, đừng gọi nhau cho có."""

LOCAL_FINISH = "gọi một agent khác xem lại. Người xem dùng du_an_so_sanh, thấy lỗi thì nói rõ lỗi, ổn thì tự gộp bằng du_an_gop. Không tự gộp việc của mình."
GITHUB_FINISH = "gọi một agent khác xem lại bằng du_an_so_sanh, ổn thì gửi bằng du_an_gui_pr. Chủ sẽ gộp trên GitHub; gộp xong thì du_an_dong_bo để lấy main mới."


def _object(required: tuple[str, ...], **props: str) -> dict[str, Any]:
    kinds = {"them_cuoi": "boolean", "tu_vi_tri": "integer"}
    return {"type": "object", "properties": {k: {"type": kinds.get(k, "string"), "description": v} for k, v in props.items()},
            "required": list(required)}


def note(settings: Settings, agent: AgentProfile) -> str:
    project = Projects(settings).active()
    if project is None:
        return ""
    return NOTE.format(name=project["name"], brief=project["brief"] or "(chủ chưa ghi)", me=agent.id.replace("_", "-"),
                       finish=GITHUB_FINISH if project["github"] else LOCAL_FINISH)


def tools(settings: Settings, agent: AgentProfile) -> list[Tool]:
    store = Projects(settings)
    project = store.active()
    if project is None:
        return []
    pid, linked = project["id"], bool(project["github"])

    def tool(name: str, description: str, run: Callable[[dict[str, Any]], dict[str, Any]], parameters: dict[str, Any]) -> Tool:
        async def handler(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
            def work() -> dict[str, Any]:
                current = Projects(settings).active()
                if current is None or current["id"] != pid:
                    return {"error": "Chủ vừa dừng dự án này."}
                return run(args)
            try:
                return await asyncio.to_thread(work)
            except (ProjectError, OSError, UnicodeError, subprocess.SubprocessError) as exc:
                return {"error": str(exc)}
        return Tool(name, description, handler, parameters)

    def text(args: dict[str, Any], key: str, default: str = "") -> str:
        return str(args.get(key) or default)

    def look(args: dict[str, Any]) -> dict[str, Any]:
        branch = text(args, "nhanh", MAIN)
        return {"du_an": project["name"], "nhanh_dang_xem": branch, "files": store.files(pid, branch),
                "cac_nhanh": [{"ten": b["name"], "nguoi_sua_cuoi": b["author"], "commit_chua_gop": b["ahead"]} for b in store.branches(pid)],
                "lich_su": [f"{c['sha']} {c['author']}: {c['subject']}" for c in store.log(pid, branch, 12)]}

    def read(args: dict[str, Any]) -> dict[str, Any]:
        content, start = store.read(pid, text(args, "file"), text(args, "nhanh", MAIN)), max(0, int(args.get("tu_vi_tri") or 0))
        end = start + READ_CHARS
        return {"noi_dung": content[start:end], "tong_ky_tu": len(content), **({"doc_tiep_tu_vi_tri": end} if end < len(content) else {})}

    def write(args: dict[str, Any]) -> dict[str, Any]:
        return store.write(pid, text(args, "nhanh"), text(args, "file"), text(args, "noi_dung"), text(args, "ghi_chu"), agent.name, agent.id,
                           append=bool(args.get("them_cuoi")))

    def edit(args: dict[str, Any]) -> dict[str, Any]:
        return store.replace(pid, text(args, "nhanh"), text(args, "file"), text(args, "doan_cu"), text(args, "doan_moi"), text(args, "ghi_chu"),
                             agent.name, agent.id)

    branch_help, note_help = "Tên nhánh việc (chưa có thì tự tạo từ main), không được là main", "Một câu: thay đổi gì (nội dung commit)"
    found = [
        tool("du_an_xem", "Xem dự án đang làm: danh sách file, các nhánh, lịch sử commit.", look, _object((), nhanh="Nhánh cần xem, mặc định main")),
        tool("du_an_doc", "Đọc một file trong dự án (.docx được đổi sang markdown).", read,
             _object(("file",), file="Đường dẫn file", nhanh="Mặc định main", tu_vi_tri="Đọc từ ký tự thứ mấy (file dài)")),
        tool("du_an_ghi", "Tạo file mới hoặc ghi đè cả file rồi commit. Nhận file chữ và code (md, txt, html, css, js, json, c, py...); "
             "file .docx thì viết nội dung bằng markdown.", write,
             _object(("nhanh", "file", "noi_dung", "ghi_chu"), nhanh=branch_help, file="Ví dụ src/game.js", noi_dung="Toàn bộ nội dung file",
                     ghi_chu=note_help, them_cuoi="true: nối vào cuối file thay vì ghi đè")),
        tool("du_an_sua", "Thay một đoạn trong file rồi commit. Đoạn cũ phải chép đúng từng ký tự và chỉ có một chỗ.", edit,
             _object(("nhanh", "file", "doan_cu", "doan_moi", "ghi_chu"), nhanh=branch_help, file="Đường dẫn file", doan_cu="Đoạn đang có",
                     doan_moi="Đoạn thay vào", ghi_chu=note_help)),
        tool("du_an_xoa", "Xoá một file trên nhánh việc rồi commit.",
             lambda a: store.delete(pid, text(a, "nhanh"), text(a, "file"), text(a, "ghi_chu"), agent.name, agent.id),
             _object(("nhanh", "file"), nhanh=branch_help, file="Đường dẫn file", ghi_chu=note_help)),
        tool("du_an_so_sanh", "Xem một nhánh thay đổi gì so với main, để duyệt việc của agent khác.",
             lambda a: {"thay_doi": store.diff(pid, text(a, "nhanh"), 24_000) or "(không có gì mới)"}, _object(("nhanh",), nhanh="Nhánh cần xem")),
    ]
    async def try_it(args: dict[str, Any], ctx: ToolContext) -> dict[str, Any]:
        current = Projects(settings).active()
        if current is None or current["id"] != pid:
            return {"error": "Chủ vừa dừng dự án này."}
        actions = args.get("thao_tac")
        try:
            return await play_test.play(store, pid, text(args, "nhanh", MAIN), actions if isinstance(actions, list) else [])
        except (ProjectError, play_test.PlayTestUnavailable, OSError) as exc:
            return {"error": str(exc)}

    number = {"type": "number"}
    step = {"type": "object", "properties": {"loai": {"type": "string", "enum": ["cham", "vuot", "cho"]}, "x": number, "y": number,
                                              "x2": number, "y2": number, "giay": number}, "required": ["loai"]}
    found.append(Tool("du_an_chay_thu", "Chạy thử index.html của một nhánh trên màn hình điện thoại: báo lỗi JavaScript, file thiếu, "
                      "hình có chuyển động hay đổi sau mỗi thao tác. Toạ độ x, y tính theo phần trăm màn hình (0-100).", try_it,
                      {"type": "object", "properties": {"nhanh": {"type": "string", "description": "Mặc định main"},
                                                        "thao_tac": {"type": "array", "items": step, "description": "Tối đa 12 bước"}},
                       "required": []}))
    if linked:
        found += [
            tool("du_an_gui_pr", "Đẩy nhánh việc lên GitHub và mở pull request cho chủ duyệt.",
                 lambda a: github.open_pr(store, pid, text(a, "nhanh"), text(a, "tieu_de"), text(a, "mo_ta"), agent.name),
                 _object(("nhanh", "tieu_de", "mo_ta"), nhanh="Nhánh việc", tieu_de="Tiêu đề", mo_ta="Làm gì, chủ cần thử chỗ nào")),
            tool("du_an_dong_bo", "Lấy main mới nhất từ GitHub về.", lambda a: github.sync(store, pid), _object(())),
        ]
    else:
        found.append(tool("du_an_gop", "Gộp nhánh của agent KHÁC vào main sau khi đã xem kỹ. Không gộp được nhánh do chính mình viết.",
                          lambda a: store.merge(pid, text(a, "nhanh"), agent.name, agent.id, reviewer=True), _object(("nhanh",), nhanh="Nhánh cần gộp")))
    return found


__all__ = ["PROJECT_OUTPUT_TOKENS", "PROJECT_ROUNDS", "note", "tools"]
