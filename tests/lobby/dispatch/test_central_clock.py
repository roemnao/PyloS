"""Đồng hồ trung tâm và lịch riêng của từng agent."""

from __future__ import annotations

import asyncio
from datetime import datetime

import pytest

from pylos.lobby.dispatch.clock.vietnam_time import VN_TZ
from pylos.lobby.dispatch.registry.agent_registry import AgentProfile
from pylos.lobby.dispatch.scheduler import central_clock, cron_time
from pylos.lobby.dispatch.scheduler.central_clock import CentralClock, request_path
from pylos.lobby.dispatch.scheduler.schedule_book import SELF, ScheduleBook, ScheduleError

HOUR = 3600 * 1000


def at(text: str) -> int:
    return int(datetime.strptime(text, "%d/%m/%Y %H:%M").replace(tzinfo=VN_TZ).timestamp() * 1000)


def after(when: str, text: str) -> str:
    return datetime.fromtimestamp(cron_time.parse(when).next_after(at(text)) / 1000, VN_TZ).strftime("%d/%m/%Y %H:%M")


@pytest.mark.parametrize("when,now,expected", [
    ("30 9 * * *", "30/12/2026 09:00", "30/12/2026 09:30"),
    ("30 9 * * *", "30/12/2026 09:30", "31/12/2026 09:30"),
    ("9:30", "31/12/2026 10:00", "01/01/2027 09:30"),
    ("9h", "31/12/2026 08:00", "31/12/2026 09:00"),
    ("0 8 * * 1-5", "01/01/2027 09:00", "04/01/2027 08:00"),  # 1/1/2027 là thứ Sáu
    ("0 8 * * 7", "01/01/2027 09:00", "03/01/2027 08:00"),
    ("0 0 29 2 *", "01/03/2027 00:00", "29/02/2028 00:00"),
    ("mỗi 20 phút", "01/01/2027 09:01", "01/01/2027 09:20"),
    ("0 8 13 * 5", "02/01/2027 00:00", "08/01/2027 08:00"),  # có cả ngày lẫn thứ: khớp một trong hai
])
def test_next_time(when, now, expected):
    assert after(when, now) == expected


@pytest.mark.parametrize("bad", ["", "x", "60 * * * *", "* 24 * * *", "0 0 30 2 *", "* * *", "*/0 * * * *", "5-1 * * * *", "mỗi 0 giờ", None])
def test_bad_times_are_refused(bad):
    with pytest.raises(cron_time.CronError):
        cron_time.parse(bad)


def test_descriptions_and_gaps():
    assert cron_time.parse("5 9,14 * * *").describe() == "9:05, 14:05 mỗi ngày"
    assert cron_time.parse("0 8 * * 1,3").describe() == "8:00 thứ Hai, thứ Tư"
    assert cron_time.parse("mỗi 20 phút").min_gap() == 20 and cron_time.parse("50 23,0 * * *").min_gap() == 60
    assert cron_time.parse("0,1 0 * * *").min_gap() == 1 and cron_time.parse("9:30").min_gap() == 1440


def test_schedule_book_limits_and_ownership(tmp_path):
    book = ScheduleBook(tmp_path, "mira")
    assert [j.id for j in book.jobs()] == ["free", "reflect", "dream", "grow"] and not (tmp_path / "schedule").exists()
    mine = book.add(title="Đọc báo", when="8:00", prompt="đọc", by=SELF)
    owners = book.add(title="Báo cáo", when="mỗi 10 phút", prompt="làm")
    with pytest.raises(ScheduleError):
        book.add(title="Dồn dập", when="mỗi 10 phút", prompt="x", by=SELF)
    with pytest.raises(ScheduleError):
        book.remove(owners.id, by=SELF)
    with pytest.raises(ScheduleError):
        book.update("dream", {"enabled": False}, by=SELF)  # agent không tự tắt được việc của hệ thống
    with pytest.raises(ScheduleError):
        book.remove("dream")
    book.update("dream", {"enabled": False, "when": "4:00"})
    for n in range(4):
        book.add(title=f"Việc {n}", when="8:00", prompt="x", by=SELF)
    with pytest.raises(ScheduleError):
        book.add(title="Quá nhiều", when="8:00", prompt="x", by=SELF)
    again = ScheduleBook(tmp_path, "mira")
    assert (again.get("dream").enabled, again.get("dream").when, again.get(mine.id).title) == (False, "0 4 * * *", "Đọc báo")


class World:
    def __init__(self, tmp_path):
        self.dir, self.now = tmp_path, at("30/12/2026 07:00")
        self.agents = [AgentProfile("mira", "Mira"), AgentProfile("khoa", "Khoa")]
        self.ran, self.why, self.gates, self.fail = [], "", {}, set()
        for agent in self.agents:
            for job in ("free", "reflect", "dream", "grow"):
                self.book(agent.id).update(job, {"enabled": False})
        self.make()

    def make(self):
        self.clock = CentralClock(lambda: self.agents, self.book, self.dir, self.run, lambda a, j: self.why, lambda: self.now)

    def book(self, agent_id):
        return ScheduleBook(self.dir / agent_id, agent_id)

    async def run(self, agent, job):
        self.ran.append((agent.id, job.title))
        if agent.id in self.gates:
            await self.gates[agent.id].wait()
        if agent.id in self.fail:
            raise RuntimeError("hỏng")
        return "xong"

    async def go(self, text):
        self.now = at(text)
        self.clock.tick()
        await asyncio.sleep(0)
        if not self.gates:
            await self.clock.settle()


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


async def test_each_agent_wakes_on_its_own_schedule_once(world):
    world.book("mira").add(title="A", when="8:00", prompt="x")
    world.book("khoa").add(title="B", when="9:00", prompt="x")
    await world.go("30/12/2026 07:00")
    await world.go("30/12/2026 08:00")
    await world.go("30/12/2026 08:01")
    assert world.ran == [("mira", "A")]
    world.make()  # bot khởi động lại: không chạy lại việc đã chạy
    await world.go("30/12/2026 09:05")
    assert world.ran == [("mira", "A"), ("khoa", "B")]
    await world.go("31/12/2026 08:00")
    assert world.ran[-1] == ("mira", "A") and len(world.ran) == 3


async def test_a_stuck_or_failing_agent_does_not_delay_another(world):
    for agent in ("mira", "khoa"):
        world.book(agent).add(title="A", when="mỗi 1 giờ", prompt="x")
    await world.go("30/12/2026 07:30")
    world.gates["mira"] = asyncio.Event()
    world.fail = {"khoa"}
    await world.go("30/12/2026 08:00")
    await world.go("30/12/2026 09:00")
    assert world.ran.count(("khoa", "A")) == 2 and world.ran.count(("mira", "A")) == 1  # Mira đang bận, không chồng việc
    row = next(iter(world.clock.state["khoa"][j] for j in world.clock.state["khoa"] if j.startswith("viec_")))
    assert row["ok"] is False and "RuntimeError" in row["result"]
    world.gates["mira"].set()
    await world.clock.settle()


async def test_a_failed_dream_is_tried_again_but_a_task_is_not(world):
    world.book("mira").update("dream", {"enabled": True, "when": "8:00"})
    world.book("khoa").add(title="A", when="8:00", prompt="x")
    await world.go("30/12/2026 07:00")
    world.fail = {"mira", "khoa"}
    for minute in ("08:00", "08:05", "08:15", "08:30", "08:45", "09:00"):
        await world.go(f"30/12/2026 {minute}")
    assert [who for who, _ in world.ran].count("mira") == 3 and [who for who, _ in world.ran].count("khoa") == 1
    world.fail = set()
    await world.go("31/12/2026 08:00")
    assert world.clock.state["mira"]["dream"]["ok"] and len(world.ran) == 6


async def test_too_long_a_job_is_cut(world, monkeypatch):
    monkeypatch.setattr(central_clock, "JOB_TIMEOUT", 0.02)
    job = world.book("mira").add(title="A", when="8:00", prompt="x")
    world.gates["mira"] = asyncio.Event()
    await world.go("30/12/2026 07:00")
    await world.go("30/12/2026 08:00")
    await world.clock.settle()
    assert "bị cắt" in world.clock.state["mira"][job.id]["result"] and not world.clock.working


async def test_blocked_work_waits_then_is_skipped(world):
    job = world.book("mira").add(title="A", when="8:00", prompt="x")
    await world.go("30/12/2026 07:00")
    world.why = "hết hạn mức"
    await world.go("30/12/2026 08:00")
    assert world.ran == [] and world.clock.state["mira"][job.id]["waiting"] == "hết hạn mức"
    world.why = ""
    await world.go("30/12/2026 09:00")
    assert len(world.ran) == 1
    await world.go("31/12/2026 11:00")  # bot tắt qua giờ hẹn hơn 2 tiếng
    assert len(world.ran) == 1 and "bỏ qua" in world.clock.state["mira"][job.id]["result"]


async def test_changes_and_wake_ups_never_run_old_times(world):
    job = world.book("mira").add(title="A", when="8:00", prompt="x")
    await world.go("30/12/2026 07:00")
    world.book("mira").update(job.id, {"when": "7:10"})
    await world.go("30/12/2026 07:30")  # giờ mới đã qua trước khi đồng hồ thấy: đợi hôm sau
    assert world.ran == []
    world.agents[0] = AgentProfile("mira", "Mira", autonomy=False)
    await world.go("31/12/2026 07:15")
    world.agents[0] = AgentProfile("mira", "Mira")
    await world.go("31/12/2026 07:20")
    assert world.ran == []
    await world.go("01/01/2027 07:10")
    assert world.ran == [("mira", "A")]


async def test_after_a_long_break_a_fresh_time_still_counts(world):
    world.book("mira").update("reflect", {"enabled": True, "when": "21:00"})
    world.book("mira").add(title="A", when="mỗi 1 giờ", prompt="x")
    await world.go("28/12/2026 20:30")
    await world.go("30/12/2026 21:10")  # tắt hơn hai ngày, nhưng giờ hẹn hôm nay mới qua 10 phút
    await world.go("30/12/2026 21:11")
    assert sorted(t for _, t in world.ran) == ["A", "Tự xem lại"]


async def test_an_interrupted_or_failed_one_time_job_is_not_lost(world):
    job = world.book("mira").add(title="A", when="8:00", prompt="x", once=True)
    await world.go("30/12/2026 07:00")
    world.gates["mira"] = asyncio.Event()
    await world.go("30/12/2026 08:00")
    await world.clock.close()  # bot khởi động lại
    assert world.book("mira").get(job.id).enabled
    world.gates.clear()
    world.make()
    world.fail = {"mira"}
    await world.go("31/12/2026 08:00")
    kept = world.book("mira").get(job.id)
    assert not kept.enabled and "RuntimeError" in world.clock.state["mira"][job.id]["result"]


async def test_one_time_jobs_disappear(world):
    world.book("mira").add(title="A", when="8:00", prompt="x", once=True)
    await world.go("30/12/2026 07:00")
    await world.go("30/12/2026 08:00")
    assert world.ran == [("mira", "A")] and all(j.title != "A" for j in world.book("mira").jobs())


async def test_the_owner_can_run_a_job_now(world):
    import os
    path = request_path(world.dir, "mira", "dream")
    path.write_text("")
    os.utime(path, (world.now / 1000,) * 2)
    world.clock.take_requests()
    await world.clock.settle()
    assert world.ran == [("mira", "Mơ: sắp xếp trí nhớ")] and not path.exists()
    path.write_text("")
    os.utime(path, (world.now / 1000 - 3600,) * 2)  # bấm từ lâu, lúc bot tắt
    world.clock.take_requests()
    assert len(world.ran) == 1 and not path.exists()


async def test_a_restart_in_the_middle_of_a_job_does_not_repeat_it(world):
    job = world.book("mira").add(title="A", when="8:00", prompt="x")
    await world.go("30/12/2026 07:00")
    world.gates["mira"] = asyncio.Event()
    await world.go("30/12/2026 08:00")
    for task in world.clock.working.values():
        task._log_destroy_pending = False
    old = world.clock
    world.make()
    await world.go("30/12/2026 08:01")
    assert len(world.ran) == 1 and world.clock.state["mira"][job.id]["ok"] is False
    await old.close()
