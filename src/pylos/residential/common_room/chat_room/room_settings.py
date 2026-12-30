"""Cài đặt nhịp nói chuyện của nhóm agent (agents_room.txt). Trang quản lý ghi, bot đọc lại mỗi nhịp nên đổi là có hiệu lực ngay."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from pylos.lobby.dispatch.shared.config import Settings
from pylos.lobby.dispatch.shared.text_files import JsonObjectFile
from pylos.lobby.dispatch.shared.userdata_paths import AGENTS_ROOM_FILE

# tên -> (thấp nhất, cao nhất)
RANGES = {
    "social_min_s": (5, 3600), "social_max_s": (5, 7200), "burst_limit": (1, 30), "hourly_limit": (1, 300),
    "daily_tokens": (0, 5_000_000), "context_lines": (4, 60), "idle_minutes": (0, 1440),
}


@dataclass(frozen=True)
class RoomSettings:
    paused: bool = False
    # Chuyện phiếm: đợi ngẫu nhiên trong khoảng này rồi điều phối viên mới xem có ai muốn nói không.
    social_min_s: int = 40
    social_max_s: int = 120
    burst_limit: int = 6  # agent gọi nhau trả lời liền tối đa từng này tin liên tiếp, sau đó giãn ra như chuyện phiếm
    hourly_limit: int = 40  # tối đa từng này tin của agent trong 60 phút (chủ gọi thì vẫn trả lời)
    daily_tokens: int = 60_000  # token mỗi ngày cho cả nhóm agent; 0 = không giới hạn riêng (vẫn chịu hạn mức chung)
    context_lines: int = 16  # agent đọc lại từng này tin gần nhất khi tới lượt
    idle_minutes: int = 0  # nhóm im lặng từng này phút thì một agent tự mở chuyện (7h-23h); 0 = không tự mở

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def parse(data: dict[str, Any]) -> RoomSettings:
    """Giá trị thiếu hoặc hỏng thì dùng mặc định; ngoài khoảng thì kéo về biên."""
    values: dict[str, Any] = {"paused": bool(data.get("paused", False))}
    for name, (low, high) in RANGES.items():
        try:
            values[name] = max(low, min(high, int(data[name])))
        except (KeyError, TypeError, ValueError):
            continue
    result = RoomSettings(**values)
    if result.social_max_s < result.social_min_s:
        result = RoomSettings(**{**values, "social_max_s": result.social_min_s})
    return result


def load(settings: Settings) -> RoomSettings:
    return parse(JsonObjectFile(settings.data_dir / AGENTS_ROOM_FILE).read())


def save(settings: Settings, changes: dict[str, Any]) -> RoomSettings:
    current = load(settings).as_dict()
    result = parse({**current, **{k: v for k, v in changes.items() if k in current and v is not None}})
    JsonObjectFile(settings.data_dir / AGENTS_ROOM_FILE).write(result.as_dict())
    return result
