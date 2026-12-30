"""Đồng hồ trung tâm: gom lịch riêng của mọi agent và tới giờ thì gọi đúng agent đó dậy.

Agent không tự chạy vòng lặp nào; nó chỉ ghi lịch vào căn hộ của mình (schedule_book.py), đồng hồ này đọc và gọi `run(agent, job)`.
Mỗi agent làm một việc một lúc, các agent chạy song song: việc của agent này lỗi hay treo thì agent khác vẫn đúng giờ.

Không chạy hai lần: mốc "lần cuối" được ghi xuống đĩa TRƯỚC khi chạy. Bot tắt lúc tới giờ thì bật lại chạy bù một lần nếu chưa quá trễ.
Việc phải đợi (agent hết hạn mức, đang bận) thì được thử lại mỗi nhịp cho tới khi quá trễ rồi bỏ qua."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from pathlib import Path
from typing import Any, Awaitable, Callable

from pylos.lobby.dispatch.clock.vietnam_time import now_ms
from pylos.lobby.dispatch.registry.agent_registry import AgentProfile
from pylos.lobby.dispatch.scheduler import cron_time
from pylos.lobby.dispatch.scheduler.schedule_book import DREAM, GROW, OWNER, REFLECT, SYSTEM, Job, ScheduleBook
from pylos.lobby.dispatch.shared.text_files import JsonObjectFile
from pylos.lobby.dispatch.shared.userdata_paths import AGENT_JOB_REQUEST_PREFIX, AGENTS_CLOCK_STATE_FILE

log = logging.getLogger(__name__)

TICK_SECONDS = 5.0
LATE_MS = {SYSTEM: 20 * 3600 * 1000}  # việc của hệ thống: trễ tới 20 giờ vẫn làm bù
LATE_DEFAULT_MS = 2 * 3600 * 1000
JOB_TIMEOUT = 600  # giây; quá thì cắt để agent còn làm việc khác
RESULT_CHARS = 300
RETRY_KINDS = {REFLECT, DREAM, GROW}  # chỉ ghi kết quả ở bước cuối nên làm lại không bị trùng; việc khác có thể đã nhắn vào nhóm
RETRIES, RETRY_MS = 2, 15 * 60 * 1000
REQUEST_KEEP_MS = 10 * 60 * 1000


def request_path(system_dir: Path, agent_id: str, job_id: str) -> Path:
    """File trang quản lý tạo ra để nhờ bot chạy ngay một việc."""
    return system_dir / f"{AGENT_JOB_REQUEST_PREFIX}{agent_id}__{job_id}.request"


class CentralClock:
    def __init__(self, agents: Callable[[], list[AgentProfile]], book: Callable[[str], ScheduleBook], system_dir: Path,
                 run: Callable[[AgentProfile, Job], Awaitable[str]], blocked: Callable[[AgentProfile, Job], str] = lambda a, j: "",
                 clock: Callable[[], int] = now_ms) -> None:
        self._agents = agents  # các agent đang bật
        self._book = book
        self._run = run
        self._blocked = blocked
        self.clock = clock
        self._dir = system_dir
        self._file = JsonObjectFile(system_dir / AGENTS_CLOCK_STATE_FILE)
        # agent -> việc -> {when, last (mốc tính lần kế), started, ended, ok, result}
        self.state: dict[str, dict[str, dict[str, Any]]] = {
            str(a): {str(j): dict(row) for j, row in jobs.items() if isinstance(row, dict)}
            for a, jobs in self._file.read().items() if isinstance(jobs, dict)}
        for jobs in self.state.values():
            for row in jobs.values():
                if row.pop("doing", None):  # bot tắt giữa chừng
                    row.update(ok=False, result="bị cắt ngang vì bot tắt")
        self.working: dict[str, asyncio.Task[None]] = {}  # agent -> việc đang làm

    # ---------- trạng thái ----------

    def _save(self) -> None:
        try:
            self._file.write(self.state)
        except OSError as exc:
            log.warning("Chưa ghi được trạng thái đồng hồ trung tâm: %s", exc)

    # ---------- vòng lặp ----------

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                self.take_requests()
                self.tick()
            except Exception:  # noqa: BLE001 - đồng hồ phải chạy tiếp
                log.exception("Đồng hồ trung tâm lỗi một nhịp")
            try:
                await asyncio.wait_for(stop.wait(), TICK_SECONDS)
            except asyncio.TimeoutError:
                pass
        await self.close()

    async def close(self) -> None:
        tasks = list(self.working.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def settle(self) -> None:
        """Đợi mọi việc đang chạy xong (dùng trong test)."""
        while self.working:
            await asyncio.gather(*self.working.values(), return_exceptions=True)
            await asyncio.sleep(0)

    def tick(self) -> None:
        before = repr(self.state)
        agents = self._agents()
        awake = {a.id for a in agents if a.autonomy}
        for agent_id in [a for a in self.state if a not in awake and a not in self.working]:
            del self.state[agent_id]  # đang tắt: quên mốc, bật lại thì tính giờ từ lúc bật chứ không chạy dồn
        for agent in agents:
            if agent.id not in awake:
                continue
            try:
                self._look(agent)
            except Exception:  # noqa: BLE001 - lịch của một agent hỏng không được làm trễ agent khác
                log.exception("Không xem được lịch của agent %s", agent.id)
        if repr(self.state) != before:
            self._save()

    def _look(self, agent: AgentProfile) -> None:
        now, rows = self.clock(), self.state.setdefault(agent.id, {})
        jobs = self._book(agent.id).jobs()
        for gone in rows.keys() - {j.id for j in jobs}:
            if not rows[gone].get("doing"):
                del rows[gone]
        due: list[tuple[int, Job]] = []
        for job in jobs:
            row = rows.setdefault(job.id, {})
            if not job.enabled:
                row.pop("last", None)
                row.pop("next", None)
                continue
            if row.get("when") != job.when or not row.get("last"):  # việc mới, vừa bật lại hoặc vừa đổi giờ: tính từ bây giờ
                row.update(when=job.when, last=now)
            cron, late = cron_time.parse(job.when), LATE_MS.get(job.by, LATE_DEFAULT_MS)
            at = cron.next_after(int(row["last"]))
            if now - at > late:  # lỡ nhiều lần (bot tắt lâu): tính trễ từ lần gần đây, không phải lần lỡ đầu tiên
                at = min(at, now) if cron.next_after(now - late) > now else cron.next_after(now - late)
            row["next"] = at
            if at > now or int(row.get("retry_at") or 0) > now:
                continue
            if now - at > late:
                row.update(last=now, ended=now, ok=False, result=f"bỏ qua vì đã quá giờ: {row.pop('waiting', '') or 'lúc đó bot đang tắt'}")
                if job.once:
                    self._book(agent.id).remove(job.id)
                continue
            due.append((at, job))
        if agent.id in self.working:
            return
        for _, job in sorted(due, key=lambda pair: pair[0]):
            why = self._blocked(agent, job)
            if why:
                rows[job.id]["waiting"] = why
                continue
            self.start(agent, job)
            break

    def start(self, agent: AgentProfile, job: Job) -> bool:
        """Chạy ngay một việc; False nếu agent đang bận việc khác."""
        if agent.id in self.working:
            return False
        now = self.clock()
        row = self.state.setdefault(agent.id, {}).setdefault(job.id, {})
        before = row.get("last")
        row.pop("waiting", None)
        row.pop("retry_at", None)
        row.update(when=job.when, last=now, started=now, doing=True)
        self._save()  # ghi trước khi chạy: bot sập giữa chừng thì không chạy lại từ đầu mãi
        self.working[agent.id] = asyncio.create_task(self._work(agent, job, row, before), name=f"agent-job-{agent.id}-{job.id}")
        return True

    async def _work(self, agent: AgentProfile, job: Job, row: dict[str, Any], before: int | None) -> None:
        ok, finished, result = False, False, "bị cắt ngang vì bot tắt"
        limit = asyncio.timeout(JOB_TIMEOUT)
        try:
            async with limit:
                result = await self._run(agent, job)
            ok = finished = True
            row.pop("tries", None)
            log.info("Agent %s xong việc \"%s\": %s", agent.id, job.title, str(result)[:120])
        except Exception as exc:  # noqa: BLE001 - lỗi của việc này chỉ ghi vào chính nó
            finished = True
            result = f"quá {JOB_TIMEOUT // 60} phút chưa xong nên bị cắt" if limit.expired() else f"lỗi {type(exc).__name__}"
            log.warning("Agent %s, việc \"%s\" lỗi: %s: %s", agent.id, job.title, type(exc).__name__, str(exc)[:200])
            tries = int(row.get("tries") or 0)
            if before and job.enabled and job.kind in RETRY_KINDS and tries < RETRIES:
                row.update(last=before, tries=tries + 1, retry_at=self.clock() + RETRY_MS)
                result += ", lát nữa thử lại"
            else:
                row.pop("tries", None)
        finally:
            row.pop("doing", None)
            row.update(ended=self.clock(), ok=ok, result=" ".join(str(result or "").split())[:RESULT_CHARS])
            self.working.pop(agent.id, None)
            if job.once and finished:  # bot tắt giữa chừng thì giữ lại, tới giờ hẹn kế tiếp làm lại
                try:
                    if ok:
                        self._book(agent.id).remove(job.id)
                    else:  # lỗi: tắt chứ không xoá, để chủ thấy lý do và chạy lại được
                        self._book(agent.id).update(job.id, {"enabled": False})
                except (KeyError, OSError, ValueError):
                    pass
            self._save()

    # ---------- chạy ngay theo yêu cầu của chủ ----------

    def take_requests(self) -> None:
        """Đọc các file nhờ chạy ngay do trang quản lý tạo. Agent đang bận thì để lại, nhịp sau xem tiếp."""
        for path in self._dir.glob(f"{AGENT_JOB_REQUEST_PREFIX}*.request"):
            try:
                if self.clock() - path.stat().st_mtime * 1000 > REQUEST_KEEP_MS:  # bấm từ lúc bot đang tắt: chuyện cũ, bỏ
                    path.unlink(missing_ok=True)
                    continue
            except OSError:
                continue
            agent_id, _, job_id = path.name[len(AGENT_JOB_REQUEST_PREFIX):-len(".request")].partition("__")
            agent = next((a for a in self._agents() if a.id == agent_id and a.autonomy), None)
            job = self._book(agent_id).get(job_id) if agent is not None else None
            if agent is not None and job is not None:
                why = self._blocked(agent, replace(job, by=OWNER))  # chủ bấm chạy: được dùng cả hạn mức như việc chủ đặt
                if not why and not self.start(agent, job):
                    continue
                if why:
                    self.state.setdefault(agent_id, {}).setdefault(job_id, {}).update(ended=self.clock(), ok=False,
                                                                                      result=f"chưa chạy được: {why}")
                    self._save()
            path.unlink(missing_ok=True)


__all__ = ["CentralClock", "request_path"]
