"""Khoá API riêng của từng agent: management/owner/secrets/agent_keys.txt, {agent: {"gemini": "...", "tavily": "..."}}.

Trang quản lý ghi, bot đọc lại khi file đổi nên không cần khởi động lại. Giá trị khoá chỉ ở trong file này và trong bộ nhớ: không
trả ra API, không ghi log, không vào gói chuyển máy. Agent chưa có khoá riêng thì dùng khoá chung ở trang Cài đặt."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Callable

from pylos.lobby.dispatch.shared.text_files import JsonObjectFile

SERVICES = {"gemini": "Gemini", "tavily": "Tavily (tìm web)"}
_KEY = re.compile(r"[\x21-\x7e]{8,512}")


class AgentKeys:
    def __init__(self, path: Path, learned: Callable[[str], None] = lambda secret: None) -> None:
        self._file = JsonObjectFile(path)
        self._learned = learned  # báo giá trị khoá vừa đọc để nơi ghi log che đi
        self._stamp: tuple[int, int] | None = None
        self._keys: dict[str, dict[str, str]] = {}

    def _read(self) -> dict[str, dict[str, str]]:
        try:
            stat = self._file.path.stat()
            stamp = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            self._stamp, self._keys = None, {}
            return self._keys
        if stamp != self._stamp:
            data = self._file.read()
            self._keys = {str(agent): {s: str(v) for s, v in row.items() if s in SERVICES and v}
                          for agent, row in data.items() if isinstance(row, dict)}
            self._stamp = stamp
            for row in self._keys.values():
                for secret in row.values():
                    self._learned(secret)
        return self._keys

    def get(self, agent_id: str, service: str = "gemini") -> str:
        return self._read().get(agent_id, {}).get(service, "")

    def status(self, agent_id: str) -> dict[str, bool]:
        """Khoá nào đã đặt (không bao giờ kèm giá trị)."""
        row = self._read().get(agent_id, {})
        return {service: bool(row.get(service)) for service in SERVICES}

    def set(self, agent_id: str, service: str, value: str) -> None:
        """Ghi hoặc xoá (value rỗng) một khoá. Ném ValueError nếu khoá sai dạng (thông báo không chứa khoá)."""
        value = value.strip()
        if service not in SERVICES:
            raise ValueError("Không có loại khoá này")
        if value and not _KEY.fullmatch(value):
            raise ValueError("Khoá không hợp lệ: phải dài 8-512 ký tự, không có dấu cách hay dấu tiếng Việt")
        data: dict[str, Any] = self._file.read()
        row = data.get(agent_id) if isinstance(data.get(agent_id), dict) else {}
        row = {**row, service: value} if value else {k: v for k, v in row.items() if k != service}
        if row:
            data[agent_id] = row
        else:
            data.pop(agent_id, None)
        self._file.write(data)

    def forget(self, agent_id: str) -> None:
        data = self._file.read()
        if data.pop(agent_id, None) is not None:
            self._file.write(data)


__all__ = ["AgentKeys", "SERVICES"]
