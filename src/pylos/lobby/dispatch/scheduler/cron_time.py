"""Giờ hẹn kiểu cron, theo giờ Việt Nam: "phút giờ ngày tháng thứ" ("30 9 * * 1-5"). Nhận thêm cách viết tắt cho người và cho agent:
"9:30" (mỗi ngày), "mỗi 4 giờ", "mỗi 20 phút"."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from pylos.lobby.dispatch.clock.vietnam_time import VN_TZ

DAY_NAMES = ("Chủ Nhật", "thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy")
_FIELDS = (("phút", 0, 59), ("giờ", 0, 23), ("ngày", 1, 31), ("tháng", 1, 12), ("thứ", 0, 7))
_SEARCH_DAYS = 366 * 9  # đủ để gặp 29/2 kể cả quanh năm 2100


class CronError(ValueError):
    """Giờ hẹn viết sai; thông báo đã sẵn sàng để hiện cho người dùng (hoặc trả cho agent)."""


def _field(text: str, name: str, low: int, high: int) -> tuple[int, ...]:
    found: set[int] = set()
    for part in text.split(","):
        match = re.fullmatch(r"(?:(\*)|(\d{1,2})(?:-(\d{1,2}))?)(?:/(\d{1,2}))?", part)
        if not match:
            raise CronError(f"Không hiểu \"{text}\" ở phần {name} của giờ hẹn.")
        star, first, last, step = match.groups()
        start = low if star else int(first)
        end = high if star or (step and last is None) else int(last if last is not None else first)
        if not (low <= start <= end <= high) or step == "0":
            raise CronError(f"Phần {name} phải nằm trong khoảng {low}-{high}.")
        found.update(range(start, end + 1, int(step or 1)))
    return tuple(sorted(found))


@dataclass(frozen=True)
class CronTime:
    text: str  # dạng 5 phần đã chuẩn hoá
    minutes: tuple[int, ...]
    hours: tuple[int, ...]
    days: tuple[int, ...]
    months: tuple[int, ...]
    weekdays: tuple[int, ...]  # 0 = Chủ Nhật
    any_day: bool
    any_weekday: bool

    def _on(self, day: datetime) -> bool:
        if day.month not in self.months:
            return False
        by_day, by_weekday = day.day in self.days, day.isoweekday() % 7 in self.weekdays
        # Như cron: chỉ rõ cả ngày lẫn thứ thì khớp một trong hai là chạy.
        return by_day and by_weekday if self.any_day or self.any_weekday else by_day or by_weekday

    def next_after(self, ms: int) -> int:
        """Lần tới SAU thời điểm `ms` (epoch ms)."""
        start = datetime.fromtimestamp(ms / 1000, VN_TZ).replace(second=0, microsecond=0) + timedelta(minutes=1)
        midnight = start.replace(hour=0, minute=0)
        for offset in range(_SEARCH_DAYS):
            day = midnight + timedelta(days=offset)
            if not self._on(day):
                continue
            for hour in self.hours:
                for minute in self.minutes:
                    moment = day.replace(hour=hour, minute=minute)
                    if moment >= start:
                        return int(moment.timestamp() * 1000)
        raise CronError("Giờ hẹn này không bao giờ tới (ví dụ 30 tháng 2).")

    def min_gap(self) -> int:
        """Khoảng ngắn nhất (phút) giữa hai lần chạy liền nhau trong ngày."""
        times = [h * 60 + m for h in self.hours for m in self.minutes]
        return min([b - a for a, b in zip(times, times[1:])] + [times[0] + 1440 - times[-1]])

    def describe(self) -> str:
        """Câu ngắn cho người đọc."""
        daily = self.any_day and self.any_weekday and len(self.months) == 12
        minute, hour, *_ = self.text.split()
        if daily and hour == "*" and minute.startswith("*/"):
            return f"mỗi {minute[2:]} phút"
        if daily and hour == "*" and len(self.minutes) == 1:
            return f"mỗi giờ, phút {self.minutes[0]:02d}"
        if daily and hour.startswith("*/") and len(self.minutes) == 1:
            return f"mỗi {hour[2:]} giờ (phút {self.minutes[0]:02d})"
        if len(self.hours) * len(self.minutes) > 6:
            return self.text
        when = ", ".join(f"{h}:{m:02d}" for h in self.hours for m in self.minutes)
        if not self.any_weekday:
            when += " " + ", ".join(DAY_NAMES[d] for d in self.weekdays)
        if not self.any_day:
            when += (" hoặc" if not self.any_weekday else "") + " ngày " + ", ".join(map(str, self.days))
        if len(self.months) < 12:
            when += " tháng " + ", ".join(map(str, self.months))
        return when if not daily else f"{when} mỗi ngày"


def parse(text: str) -> CronTime:
    raw = " ".join(str(text or "").lower().split())
    if match := re.fullmatch(r"(?:hằng ngày |hàng ngày |mỗi ngày )?(?:lúc )?(\d{1,2})(?::|h)(\d{2})?", raw):
        raw = f"{int(match[2] or 0)} {int(match[1])} * * *"
    elif match := re.fullmatch(r"(?:mỗi|moi|every) (\d{1,2}) ?(giờ|gio|h|tiếng|phút|phut|m)", raw):
        amount, unit = int(match[1]), match[2]
        minutes = unit in ("phút", "phut", "m")
        if not 1 <= amount <= (59 if minutes else 23):
            raise CronError("\"mỗi N giờ\" nhận 1-23, \"mỗi N phút\" nhận 1-59.")
        raw = f"*/{amount} * * * *" if minutes else f"0 */{amount} * * *"
    parts = raw.split()
    if len(parts) != 5:
        raise CronError("Giờ hẹn viết theo cron 5 phần \"phút giờ ngày tháng thứ\" (ví dụ \"30 9 * * 1-5\"), hoặc \"9:30\", \"mỗi 4 giờ\".")
    values = [_field(part, *spec) for part, spec in zip(parts, _FIELDS)]
    values[4] = tuple(sorted({d % 7 for d in values[4]}))
    cron = CronTime(raw, *values, any_day=len(values[2]) == 31, any_weekday=len(values[4]) == 7)
    cron.next_after(0)  # ném lỗi nếu không bao giờ tới
    return cron


__all__ = ["CronError", "CronTime", "parse"]
