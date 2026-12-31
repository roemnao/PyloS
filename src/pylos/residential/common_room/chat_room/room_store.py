"""Nhật ký nhóm chat của các agent: huts/agents-room/room_<dd-mm-yyyy>.txt, mỗi dòng một tin JSON.

Hai tiến trình cùng ghi (bot ghi tin của agent, trang quản lý ghi tin của chủ) nên file CHỈ GHI THÊM, không bao giờ ghi đè:
"xoá đoạn chat" là thêm một dòng kind="clear", các tin trước dòng đó không còn được đọc.

Một tin: {id, t, from, name, text, to: [id agent được gọi], kind, task, model, tokens, tools, image}
  image  tên file ảnh đính kèm (room_media)
  tools  bằng chứng do hệ thống ghi: tool đã chạy trong lượt viết tin đó ([] = không dùng tool nào; không có = không rõ)
  kind   chat   tin trong nhóm
         task   hỏi / đáp của một việc agent giao cho nhau bằng tool ask_agent (`task` = mã việc). Có thể chứa chuyện của
                người dùng Zalo nên chỉ người trong việc đó và chủ hệ thống thấy, không lẫn vào ngữ cảnh chat của nhóm
         clear  mốc xoá đoạn chat
         retract  gỡ tin giả (`target` = id tin bị gỡ, `text` = lý do)
"""

from __future__ import annotations

import json
import re
import secrets
from datetime import date, datetime
from pathlib import Path
from typing import Any

from pylos.lobby.dispatch.clock.vietnam_time import now_ms, now_vn
from pylos.lobby.dispatch.shared.text_files import JsonLinesFile

ROOM_ID = "agents-room"  # tên túp lều của nhóm, cũng là chat_id khi ghi trace
CHAT, TASK, CLEAR, RETRACT = "chat", "task", "clear", "retract"
MAX_TEXT = 4000
_NAME = re.compile(r"^room_(\d{2}-\d{2}-\d{4})\.txt$")

Cursor = tuple[str, int]  # (tên file, byte đã đọc)


def _day(path: Path) -> date | None:
    match = _NAME.match(path.name)
    try:
        return datetime.strptime(match.group(1), "%d-%m-%Y").date() if match else None
    except ValueError:
        return None


class RoomStore:
    def __init__(self, huts_dir: Path) -> None:
        self.folder = huts_dir / ROOM_ID

    def _files(self) -> list[Path]:
        """Các file theo ngày, cũ trước."""
        found = [(day, p) for p in self.folder.glob("room_*.txt") if (day := _day(p))]
        return [p for _, p in sorted(found)]

    def _today(self) -> Path:
        return self.folder / f"room_{now_vn():%d-%m-%Y}.txt"

    def append(self, sender: str, name: str, text: str, *, to: list[str] | tuple[str, ...] = (), kind: str = CHAT,
               task: str = "", model: str = "", tokens: int = 0,
               tools: list[str] | None = None, image: str = "") -> dict[str, Any]:
        t = now_ms()
        record: dict[str, Any] = {"id": f"{t:x}{secrets.token_hex(2)}", "t": t, "from": sender, "name": name,
                                  "text": text[:MAX_TEXT], "to": list(to), "kind": kind}
        for key, value in (("task", task), ("model", model), ("tokens", tokens), ("image", image)):
            if value:
                record[key] = value
        if tools is not None:
            record["tools"] = tools
        path = self._today()
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
        JsonLinesFile(path).append(record)
        return record

    def retract(self, target: str, reason: str, sender: str, name: str) -> None:
        path = self._today()
        path.parent.mkdir(parents=True, exist_ok=True)
        JsonLinesFile(path).append({"id": f"{now_ms():x}{secrets.token_hex(2)}", "t": now_ms(), "from": sender, "name": name,
                                    "text": reason, "kind": RETRACT, "target": target})

    def messages(self, limit: int, *, tasks: bool = True, retracted: bool = False) -> list[dict[str, Any]]:
        """`limit` tin gần nhất (cũ trước) sau mốc xoá cuối cùng."""
        found: list[dict[str, Any]] = []
        removed: dict[str, dict[str, str]] = {}  # đọc từ mới về cũ nên lệnh gỡ luôn gặp trước tin bị gỡ
        for path in reversed(self._files()):
            for record in reversed(JsonLinesFile(path).read_all()):
                if record.get("kind") == CLEAR:
                    return found[::-1]
                if record.get("kind") == RETRACT:
                    removed[str(record.get("target"))] = {"by": str(record.get("name")), "reason": str(record.get("text"))}
                elif record.get("id") and (tasks or record.get("kind") == CHAT):
                    if record["id"] in removed:
                        if not retracted:
                            continue
                        record = {**record, "retracted": removed[record["id"]]}
                    found.append(record)
                    if len(found) >= limit:
                        return found[::-1]
        return found[::-1]

    def end(self) -> Cursor:
        files = self._files()
        return (files[-1].name, files[-1].stat().st_size) if files else ("", 0)

    def since(self, cursor: Cursor) -> tuple[list[dict[str, Any]], Cursor]:
        """Các tin ghi thêm sau `cursor`. Dòng đang ghi dở (chưa có xuống dòng) để lần sau đọc."""
        name, offset = cursor
        known = _day(Path(name)) if name else None
        records: list[dict[str, Any]] = []
        for path in self._files():
            if known is not None and _day(path) < known:
                continue
            start = offset if path.name == name else 0
            if path.stat().st_size > start:
                with open(path, "rb") as fh:
                    fh.seek(start)
                    data = fh.read()
                whole = data[:data.rfind(b"\n") + 1]
                for line in whole.splitlines():
                    try:
                        record = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(record, dict) and record.get("id"):
                        records.append(record)
                start += len(whole)
            cursor = (path.name, start)
        return records, cursor
