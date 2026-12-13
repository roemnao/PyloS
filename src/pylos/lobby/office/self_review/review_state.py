"""data/evaluation_state.txt: mức /adapt của từng chat và đã đọc tới đâu (dùng chung cho /evaluate và lượt tự gọi).

{chat_id: {"level": "high|medium|low|none", "last_run": ms, "read": {"main": t, "filter": t}}}"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from pylos.lobby.dispatch.shared.text_files import JsonObjectFile

from .experience import TARGETS

HOUR_MS = 3_600_000
INTERVALS_MS = {"high": 3 * HOUR_MS, "medium": 12 * HOUR_MS, "low": 24 * HOUR_MS}
OFF = "none"
LEVELS = (*INTERVALS_MS, OFF)


class ReviewState:
    def __init__(self, path: Path) -> None:
        self._file = JsonObjectFile(path)

    def all(self) -> dict[str, dict[str, Any]]:
        return {k: v for k, v in self._file.read().items() if isinstance(v, dict)}

    def level(self, chat_id: str) -> str:
        level = self.all().get(chat_id, {}).get("level")
        return level if level in INTERVALS_MS else OFF

    def read_until(self, chat_id: str, target: str) -> int:
        return int((self.all().get(chat_id, {}).get("read") or {}).get(target) or 0)

    def set_level(self, chat_id: str, level: str, now: int) -> None:
        data = self.all()
        entry = data.get(chat_id, {})
        if level != OFF:
            if entry.get("level") not in INTERVALS_MS:
                entry["last_run"] = now  # vừa bật: lượt đầu sau đúng một quãng
            read = entry.setdefault("read", {})
            for target in TARGETS:
                read.setdefault(target, now)  # chưa đọc lần nào thì tính từ lúc bật
        elif not entry:
            return
        entry["level"] = level
        data[chat_id] = entry
        self._file.write(data)

    def mark_read(self, chat_id: str, target: str, until: int) -> None:
        data = self.all()
        read = data.setdefault(chat_id, {}).setdefault("read", {})
        read[target] = max(int(read.get(target) or 0), until)
        self._file.write(data)

    def mark_run(self, chat_id: str, now: int) -> None:
        data = self.all()
        data.setdefault(chat_id, {})["last_run"] = now
        self._file.write(data)
