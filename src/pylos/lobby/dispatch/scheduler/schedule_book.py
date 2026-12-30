"""Lịch riêng của một agent, nằm trong căn hộ của nó: residents/<id>/schedule/jobs.txt. Đồng hồ trung tâm (central_clock.py) gom lại.

Bốn việc của hệ thống luôn có mặt (đổi giờ, bật tắt được, không xoá được); còn lại do chủ hoặc chính agent đặt.
Chưa có file thì dùng lịch mặc định, phút lệch nhau theo tên agent để cả nhóm không cùng làm một lúc."""

from __future__ import annotations

import secrets
import zlib
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

from pylos.lobby.dispatch.scheduler import cron_time
from pylos.lobby.dispatch.shared.text_files import JsonObjectFile

FREE, REFLECT, DREAM, GROW, DO = "free", "reflect", "dream", "grow", "do"
OWNER, SELF, SYSTEM = "owner", "self", "system"
MAX_JOBS = 20  # tổng số việc của một agent
MAX_SELF_JOBS = 5  # agent tự đặt cho mình nhiều nhất từng này việc
MIN_GAP = {OWNER: 5, SELF: 60}  # phút, giữa hai lần chạy
MAX_PROMPT = 1000


class ScheduleError(ValueError):
    """Thông báo đã sẵn sàng để hiện cho người dùng."""


@dataclass(frozen=True)
class Job:
    id: str
    title: str
    when: str
    kind: str = DO
    prompt: str = ""
    enabled: bool = True
    by: str = OWNER
    once: bool = False  # chạy xong một lần thì xoá

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def default_jobs(agent_id: str) -> list[Job]:
    minute = zlib.crc32(agent_id.encode()) % 60
    return [
        Job(FREE, "Giờ của riêng mình", f"{minute} 9,14,19 * * *", FREE, by=SYSTEM),
        Job(REFLECT, "Tự xem lại", f"{minute} 21 * * *", REFLECT, by=SYSTEM),
        Job(DREAM, "Mơ: sắp xếp trí nhớ", f"{minute} 2 * * *", DREAM, by=SYSTEM),
        Job(GROW, "Thử một cách mới", f"{minute} 3 * * 1,3,5", GROW, by=SYSTEM),
    ]


def _parse(data: Any) -> Job | None:
    if not isinstance(data, dict) or not data.get("id"):
        return None
    try:
        when = cron_time.parse(data.get("when")).text
    except cron_time.CronError:
        return None
    by = data.get("by") if data.get("by") in (OWNER, SELF) else OWNER
    return Job(str(data["id"])[:40], " ".join(str(data.get("title") or "").split())[:80] or "Việc chưa đặt tên", when, DO,
               str(data.get("prompt") or "")[:MAX_PROMPT], bool(data.get("enabled", True)), by, bool(data.get("once")))


class ScheduleBook:
    def __init__(self, apartment: Path, agent_id: str) -> None:
        self.agent_id = agent_id
        self._file = JsonObjectFile(apartment / "schedule" / "jobs.txt")

    def jobs(self) -> list[Job]:
        stored = self._file.read().get("jobs")
        rows = {str(r.get("id")): r for r in stored if isinstance(r, dict)} if isinstance(stored, list) else {}
        found = []
        for job in default_jobs(self.agent_id):
            row = rows.pop(job.id, None)
            if row is not None:
                try:
                    job = replace(job, when=cron_time.parse(row.get("when")).text, enabled=bool(row.get("enabled", True)))
                except cron_time.CronError:
                    job = replace(job, enabled=bool(row.get("enabled", True)))
            found.append(job)
        return found + [job for row in rows.values() if (job := _parse(row)) is not None]

    def get(self, job_id: str) -> Job | None:
        return next((j for j in self.jobs() if j.id == job_id), None)

    def _save(self, jobs: list[Job]) -> None:
        self._file.write({"jobs": [j.as_dict() for j in jobs]})

    @staticmethod
    def _when(text: Any, by: str) -> str:
        try:
            cron = cron_time.parse(text)
        except cron_time.CronError as exc:
            raise ScheduleError(str(exc)) from None
        if cron.min_gap() < MIN_GAP[by]:
            raise ScheduleError(f"Hai lần chạy phải cách nhau ít nhất {MIN_GAP[by]} phút.")
        return cron.text

    def add(self, *, title: str, when: str, prompt: str, by: str = OWNER, once: bool = False) -> Job:
        jobs = self.jobs()
        if len(jobs) >= MAX_JOBS:
            raise ScheduleError(f"Mỗi agent có tối đa {MAX_JOBS} việc trong lịch.")
        if by == SELF and sum(j.by == SELF for j in jobs) >= MAX_SELF_JOBS:
            raise ScheduleError(f"Agent tự đặt được tối đa {MAX_SELF_JOBS} việc. Xoá bớt việc cũ rồi đặt lại.")
        title, prompt = " ".join(title.split())[:80], prompt.strip()
        if not title or not prompt:
            raise ScheduleError("Việc trong lịch phải có tên và nội dung cần làm.")
        if len(prompt) > MAX_PROMPT:
            raise ScheduleError(f"Nội dung việc dài quá {MAX_PROMPT} ký tự.")
        job = Job(f"viec_{secrets.token_hex(3)}", title, self._when(when, by), DO, prompt, True, by, once)
        self._save([*jobs, job])
        return job

    def update(self, job_id: str, changes: dict[str, Any], *, by: str = OWNER) -> Job:
        jobs = self.jobs()
        job = next((j for j in jobs if j.id == job_id), None)
        if job is None:
            raise KeyError(job_id)
        if by == SELF and job.by != SELF:
            raise ScheduleError("Việc này do chủ hoặc hệ thống đặt, agent không tự sửa được.")
        found: dict[str, Any] = {}
        if changes.get("when") is not None:
            found["when"] = self._when(changes["when"], by)
        if changes.get("enabled") is not None:
            found["enabled"] = bool(changes["enabled"])
        if job.kind == DO:
            for name, limit in (("title", 80), ("prompt", MAX_PROMPT)):
                if changes.get(name) is not None:
                    text = str(changes[name]).strip()
                    if not text or len(text) > limit:
                        raise ScheduleError(f"Tên và nội dung không được rỗng (tên tối đa 80 ký tự, nội dung {MAX_PROMPT}).")
                    found[name] = " ".join(text.split()) if name == "title" else text
            if changes.get("once") is not None:
                found["once"] = bool(changes["once"])
        job = replace(job, **found)
        self._save([job if j.id == job_id else j for j in jobs])
        return job

    def remove(self, job_id: str, *, by: str = OWNER) -> None:
        job = self.get(job_id)
        if job is None:
            raise KeyError(job_id)
        if job.by == SYSTEM:
            raise ScheduleError("Việc của hệ thống không xoá được, chỉ tắt được.")
        if by == SELF and job.by != SELF:
            raise ScheduleError("Việc này do chủ đặt, agent không tự xoá được.")
        self._save([j for j in self.jobs() if j.id != job_id])


__all__ = ["DO", "DREAM", "FREE", "GROW", "Job", "OWNER", "REFLECT", "SELF", "SYSTEM", "ScheduleBook", "ScheduleError", "default_jobs"]
