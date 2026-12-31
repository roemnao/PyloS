"""Nhóm chat của các agent: ai được đánh thức, khi nào, và các giới hạn chống spam."""

from __future__ import annotations

import asyncio

import pytest

from pylos.gate.fence.speech_limit.room_coordinator import called_agents
from pylos.lobby.dispatch.registry.agent_registry import DEFAULT_AGENTS, MAIN_ID, OWNER_ID
from pylos.lobby.office.agent_tools import Tool, ToolContext, ToolRegistry, call_agent
from pylos.residential.common_room.chat_room import room_settings
from pylos.residential.common_room.chat_room.chat_room import ChatRoom
from pylos.residential.common_room.chat_room.room_store import ROOM_ID, TASK, RoomStore
from pylos.residential.residents.pylos import AgentReply
from pylos.residential.residents.pylos.gemini_agent import EMPTY_REPLY

from conftest import event


class RoomAgent:
    """Gemini giả: mỗi agent nói theo kịch bản, điều phối viên trả lời theo `verdict`."""

    def __init__(self) -> None:
        self.says: dict[str, list[str]] = {}
        self.spoke: list[str] = []
        self.calls: list[dict] = []
        self.asked: list[str] = []
        self.verdict = {"who": [], "when": "none", "reason": "giả"}
        self.error: Exception | None = None
        self.tokens = 10
        self.delay = 0.0

    async def reply(self, system, turns, ctx, **overrides):
        self.calls.append({"system": system, "text": turns[-1].text, "media": turns[0].media, "ctx": ctx, **overrides})
        if self.error is not None:
            raise self.error
        self.spoke.append(ctx.user_id)
        await asyncio.sleep(self.delay)
        script = self.says.get(ctx.user_id) or ["ừ"]
        return AgentReply(script.pop(0) if len(script) > 1 else script[0], self.tokens)

    async def classify(self, system, text, **_):
        self.asked.append(text)
        if isinstance(self.verdict, Exception):
            raise self.verdict
        return dict(self.verdict), 3


@pytest.fixture
def agent():
    return RoomAgent()


@pytest.fixture
def room(make_bot):
    bot = make_bot()
    tools = ToolRegistry([Tool("web_search", "tìm", lambda a, c: {}), Tool("assign_event", "lịch", lambda a, c: {}), *call_agent.TOOLS])
    room = ChatRoom(bot, tools)
    room.now = room.clock()
    room.clock = lambda: room.now
    room.random.uniform = lambda low, high: low
    bot.room = room
    step = room.tick

    async def tick_and_settle():  # mỗi tick chỉ khởi động các lượt; đợi xếp lượt, nói xong rồi mới xem kết quả
        await step()
        await room.settle()
        await step()
        await room.settle()

    room.step, room.tick = step, tick_and_settle
    yield room
    call_agent.configure(lambda: False)


def owner(room, text):
    return room.store.append(OWNER_ID, "Chủ", text)


def said(room):
    return [(m["from"], m["text"]) for m in room.store.messages(100)]


async def ticks(room, n=5, step_s=1):
    for _ in range(n):
        await room.tick()
        room.now += step_s * 1000


def test_only_a_call_counts_as_calling():
    def who(text, sender="pylos"):
        return called_agents(text, DEFAULT_AGENTS, sender)
    assert who("@Mira tra giúp giá vàng") == ["mira"]
    assert who("khoa ơi, @mira ơi") == ["mira", "khoa"]
    assert who("Khoa, đoạn này sai") == ["khoa"]
    assert who("hôm qua Mira nói đúng đó") == []
    assert who("@all họp nhé") == ["mira", "khoa"]
    assert who("@Lila xem hộ", sender="mira") == ["pylos"]
    assert who("@Miranda ơi") == []


async def test_a_quiet_room_costs_nothing(room, agent):
    await ticks(room, 20, step_s=600)
    assert agent.calls == [] and agent.asked == []


async def test_the_owner_calling_an_agent_gets_an_answer_at_once_without_ai(room, agent):
    agent.says = {"mira": ["Có ngay"]}
    owner(room, "@Mira tra giúp giá vàng")
    await room.tick()
    assert said(room) == [("owner", "@Mira tra giúp giá vàng"), ("mira", "Có ngay")] and agent.asked == []
    assert "Chủ: @Mira tra giúp giá vàng" in agent.calls[0]["text"]


async def test_the_owner_calling_nobody_gets_the_agent_the_coordinator_picks(room, agent):
    agent.verdict = {"who": ["khoa"], "when": "now", "reason": "lỗi code"}
    owner(room, "sao code này báo lỗi")
    await room.tick()
    assert agent.spoke == ["khoa"]
    agent.verdict = RuntimeError("down")
    owner(room, "ủa rồi sao")
    await room.tick()
    assert agent.spoke[-1] == MAIN_ID  # AI lỗi: agent chính trả lời


async def test_work_is_answered_at_once_and_small_talk_waits(room, agent):
    agent.says = {"pylos": ["@Mira kiểm tra số này giúp"], "mira": ["Đúng rồi"]}
    agent.verdict = {"who": ["mira"], "when": "now", "reason": "đang chờ số"}
    owner(room, "@Pylos hỏi Mira đi")
    await ticks(room, 2)
    assert agent.spoke == ["pylos", "mira"]

    room.pending.clear()
    room.social_due = 0
    agent.says = {"pylos": ["@Mira dạo này sao"], "mira": ["Cũng ổn"]}
    agent.verdict = {"who": ["mira"], "when": "later", "reason": "xã giao"}
    owner(room, "@Pylos tám với Mira đi")
    await ticks(room, 10)
    assert agent.spoke[2:] == ["pylos"]  # chưa tới giờ
    await ticks(room, 2, step_s=40)
    assert agent.spoke[2:] == ["pylos", "mira"]


async def test_the_coordinator_cannot_wake_an_agent_nobody_called(room, agent):
    agent.says = {"mira": ["@Khoa xem giúp số này"]}
    agent.verdict = {"who": ["pylos", "khoa", "ma"], "when": "now", "reason": "việc"}
    owner(room, "@Mira xem đi")
    await ticks(room, 5)
    assert agent.spoke == ["mira", "khoa"]


async def test_several_calls_become_one_turn(room, agent):
    agent.verdict = {"who": ["khoa"], "when": "later", "reason": "xã giao"}
    room.store.append("pylos", "Pylos", "@Khoa ê")
    room.store.append("mira", "Mira", "@Khoa đâu rồi")
    await room.tick()
    assert list(room.pending) == ["khoa"]
    room.now += 60_000
    await room.tick()
    assert agent.spoke == ["khoa"] and "Pylos và Mira vừa gọi bạn" in agent.calls[0]["text"]


async def test_endless_work_between_agents_slows_down(room, agent):
    """Hai agent cứ gọi nhau "có việc" mãi: sau burst_limit tin thì phải giãn ra."""
    room_settings.save(room.bot.settings, {"burst_limit": 3})
    agent.says = {"pylos": ["@Mira tiếp"], "mira": ["@Pylos tiếp"]}
    agent.verdict = {"who": ["pylos", "mira"], "when": "now", "reason": "việc"}
    owner(room, "@Pylos bắt đầu")
    await ticks(room, 15)
    assert len(agent.spoke) == 4  # 1 tin trả lời chủ + 3 tin liền
    await ticks(room, 3, step_s=30)
    assert len(agent.spoke) > 4  # vẫn nói tiếp, chỉ chậm lại


async def test_hourly_limit_stops_agents_but_not_the_owner(room, agent):
    room_settings.save(room.bot.settings, {"hourly_limit": 2, "burst_limit": 30})
    agent.says = {"pylos": ["@Mira tiếp"], "mira": ["@Pylos tiếp"], "khoa": ["có"]}
    agent.verdict = {"who": ["pylos", "mira"], "when": "now", "reason": "việc"}
    owner(room, "@Pylos bắt đầu")
    await ticks(room, 10)
    assert len(agent.spoke) == 2
    owner(room, "@Khoa có đó không")
    await room.tick()
    assert agent.spoke[-1] == "khoa"


async def test_the_hourly_limit_pauses_a_conversation_instead_of_killing_it(room, agent, monkeypatch):
    from pylos.residential.common_room.chat_room import room_store

    monkeypatch.setattr(room_store, "now_ms", lambda: room.now)
    room_settings.save(room.bot.settings, {"hourly_limit": 2})
    agent.says = {"mira": ["@Khoa xem giúp"], "khoa": ["@Mira xem lại"]}
    agent.verdict = {"who": ["mira", "khoa"], "when": "now", "reason": "việc"}
    owner(room, "@Mira bắt đầu đi")
    await ticks(room, 40, step_s=60)
    assert len(agent.spoke) == 2 and room.status.startswith("resting")
    await ticks(room, 40, step_s=60)
    assert len(agent.spoke) > 2


async def test_daily_tokens_and_the_shared_budget_stop_the_room(room, agent):
    room_settings.save(room.bot.settings, {"daily_tokens": 25})
    agent.tokens = 30
    owner(room, "@Mira ơi")
    await room.tick()
    assert room.tokens_today() == 30 and room.bot.usage.used_today() == 30  # cộng cả vào hạn mức chung
    owner(room, "@Khoa ơi")
    await ticks(room, 3)
    assert agent.spoke == ["mira"] and "hạn mức" in room.status
    assert room.colleagues(MAIN_ID) == []


async def test_small_talk_picks_at_most_one_speaker_then_rests(room, agent):
    agent.says = {"mira": ["trời đẹp ghê"], "khoa": ["nắng thôi"]}
    owner(room, "@Mira nói gì đi")
    await room.tick()
    await room.tick()
    assert room.social_due
    agent.verdict = {"who": ["khoa", "pylos"], "when": "now", "reason": "góp ý"}
    room.now += 41_000
    await room.tick()
    assert agent.spoke == ["mira", "khoa"]
    agent.verdict = {"who": [], "when": "none", "reason": "hết chuyện"}
    await ticks(room, 5, step_s=60)
    asked = len(agent.asked)
    await ticks(room, 20, step_s=60)
    assert agent.spoke == ["mira", "khoa"] and len(agent.asked) == asked  # im hẳn, không hỏi AI thêm lần nào


async def test_an_agent_may_stay_silent_and_never_speaks_for_others(room, agent):
    agent.says = {"mira": ["[im lặng]"], "khoa": ["**Khoa:** ok\nMira: tôi nói hộ nè"], "pylos": [EMPTY_REPLY]}
    owner(room, "@Mira @Khoa @Pylos")
    await ticks(room, 4)
    assert said(room)[1:] == [("khoa", "ok")]
    assert room.used["mira"]["tokens"] == 10


async def test_pause_holds_messages_until_resumed(room, agent):
    room_settings.save(room.bot.settings, {"paused": True})
    owner(room, "@Mira ơi")
    await ticks(room, 3)
    assert agent.calls == [] and room.status == "paused" and room.colleagues(MAIN_ID) == []
    room_settings.save(room.bot.settings, {"paused": False})
    await room.tick()
    assert agent.spoke == ["mira"]


async def test_disabled_agents_are_never_woken(room, agent):
    room.registry.update("mira", {"enabled": False})
    owner(room, "@Mira ơi")
    await ticks(room, 3)
    assert "mira" not in agent.spoke


async def test_a_model_error_rests_each_agent_instead_of_hammering(room, agent):
    agent.error = RuntimeError("429")
    owner(room, "@Mira @Khoa ơi")
    await ticks(room, 10)
    assert len(agent.calls) == 2  # mỗi agent thử một lần rồi tự nghỉ
    agent.error = None
    room.now += 60_000
    await ticks(room, 2)
    assert sorted(agent.spoke) == ["khoa", "mira"]  # tin của chủ không bị rơi


async def test_giving_up_on_the_owner_after_a_long_outage(room, agent):
    agent.error = RuntimeError("503")
    owner(room, "@Mira ơi")
    await ticks(room, 40, step_s=60)
    assert room.pending == {} and 10 <= len(agent.calls) <= 17


async def test_clearing_forgets_context_and_waiting_turns(room, agent):
    agent.verdict = {"who": ["khoa"], "when": "later", "reason": "xã giao"}
    room.store.append("mira", "Mira", "@Khoa chuyện cũ")
    await room.tick()
    room.store.append(OWNER_ID, "Chủ", "", kind="clear")
    await room.tick()
    assert room.pending == {} and said(room) == []
    owner(room, "@Mira chuyện mới")
    await room.tick()
    assert "chuyện cũ" not in agent.calls[-1]["text"]


async def test_opening_a_topic_is_off_by_default_and_waits_for_silence(room, agent, monkeypatch):
    from datetime import datetime

    import pylos.residential.common_room.chat_room.chat_room as module
    await ticks(room, 3, step_s=7200)
    assert agent.calls == []
    monkeypatch.setattr(module, "now_vn", lambda: datetime(2026, 12, 30, 10, 0))
    room_settings.save(room.bot.settings, {"idle_minutes": 30})
    room.last_activity = room.now
    room.now += 29 * 60_000
    await room.tick()
    assert agent.calls == []
    room.now += 2 * 60_000
    await room.tick()
    assert len(agent.spoke) == 1 and "đang yên lặng" in agent.calls[0]["text"]


async def test_room_agents_only_get_allowed_tools_and_no_user_data(room, agent):
    owner(room, "@Mira ơi")
    await room.tick()
    call = agent.calls[0]
    assert call["tools"].names() == ["web_search", "remember", "my_schedule", "check_messages", "remove_fake_message"]  # hai cái sau chỉ đụng tới chính Mira
    room.registry.update("mira", {"autonomy": False})
    owner(room, "@Mira ơi")
    await room.tick()
    assert agent.calls[-1]["tools"].names() == ["web_search", "check_messages", "remove_fake_message"]  # kiểm chứng tin không cần sống tự chủ
    assert (call["ctx"].is_owner, call["ctx"].huts_dir, call["ctx"].data_dir, call["ctx"].chat_id) == (False, None, None, ROOM_ID)


async def test_model_and_thinking_are_per_agent(room, agent):
    room.registry.update("khoa", {"model": "gemini-x", "thinking": "high"})
    owner(room, "@Khoa @Mira ơi")
    await ticks(room, 2)
    by = {c["ctx"].user_id: c for c in agent.calls}
    assert by["khoa"]["model"] == "gemini-x" and by["khoa"]["thinking_level"] == "high" and "model" not in by["mira"]


async def test_a_restart_keeps_todays_tokens_and_answers_a_fresh_owner_message(room, agent):
    owner(room, "@Mira ơi")
    await room.tick()
    await room.step()
    owner(room, "@Khoa ơi")  # gửi lúc bot vừa tắt
    again = ChatRoom(room.bot, room.tools)
    assert again.tokens_today() == 10
    await again.tick()
    await again.settle()
    await again.tick()
    await again.settle()
    assert agent.spoke == ["mira", "khoa"]
    third = ChatRoom(room.bot, room.tools)
    await third.tick()
    await third.settle()
    assert agent.spoke == ["mira", "khoa"]  # đã trả lời rồi thì không trả lời lại


# ---------- mỗi agent một dòng việc, một bộ não ----------


async def test_agents_speak_at_the_same_time(room, agent):
    agent.delay = 0.05
    owner(room, "@Mira @Khoa ơi")
    await room.step()
    await asyncio.sleep(0)
    await room.step()
    await asyncio.sleep(0.01)
    assert room.speaking == {"mira", "khoa"} and sorted(agent.spoke) == ["khoa", "mira"]
    assert any("cũng đang soạn tin cùng lúc" in c["system"] for c in agent.calls)
    await room.settle()
    assert len(said(room)) == 3 and not room.speaking


async def test_one_slow_agent_does_not_hold_the_others(room, agent):
    gate = asyncio.Event()
    plain = agent.reply

    async def reply(system, turns, ctx, **overrides):
        if ctx.user_id == "mira":
            await gate.wait()
        return await plain(system, turns, ctx, **overrides)

    agent.reply = reply
    owner(room, "@Mira ơi")
    for text in ("@Khoa một", "@Khoa hai"):
        owner(room, text)
        for _ in range(3):
            await room.step()
            await asyncio.sleep(0.01)
            room.now += 1000
    assert [who for who, _ in said(room)].count("khoa") >= 1 and room.speaking == {"mira"}
    gate.set()
    await room.settle()
    assert said(room)[-1][0] == "mira"


async def test_one_agents_error_leaves_the_others_alone(room, agent):
    plain = agent.reply

    async def reply(system, turns, ctx, **overrides):
        if ctx.user_id == "mira":
            agent.calls.append({"ctx": ctx})
            raise RuntimeError("429")
        return await plain(system, turns, ctx, **overrides)

    agent.reply = reply
    owner(room, "@Mira ơi")
    await room.tick()
    owner(room, "@Khoa ơi")
    await ticks(room, 3)
    assert agent.spoke == ["khoa"] and room.status == "running"
    assert [a.id for a in room.colleagues(MAIN_ID)] == ["khoa"]


async def test_a_file_error_never_leaves_an_agent_stuck_speaking(room, agent, monkeypatch):
    plain, broken = room.store.messages, [True]

    def messages(n, **kw):
        if broken and "mira" in room.speaking:
            broken.clear()
            raise PermissionError("đang bị giữ")
        return plain(n, **kw)

    monkeypatch.setattr(room.store, "messages", messages)
    owner(room, "@Mira ơi")
    await ticks(room, 2)
    assert not broken and room.speaking == set()
    owner(room, "@Mira ơi lần nữa")
    await ticks(room, 2)
    assert agent.spoke == ["mira"]


async def test_asking_a_resting_agent_says_so(room, agent):
    room.brains.rest("mira")
    assert "Mira đang nghỉ" in (await room.ask(MAIN_ID, "Mira", "x"))["error"]


async def test_a_message_cleared_while_an_agent_types_is_not_answered(room, agent):
    agent.delay = 0.05
    owner(room, "@Mira ơi")
    await room.step()
    await asyncio.sleep(0)
    await room.step()
    await asyncio.sleep(0.01)
    room.store.append(OWNER_ID, "Chủ", "", kind="clear")
    await room.step()
    await room.settle()
    assert said(room) == []


async def test_an_agent_with_its_own_key_has_its_own_brain_and_quota(room, agent):
    room_settings.save(room.bot.settings, {"daily_tokens": 5})
    own, made = RoomAgent(), []
    room.brains._make = lambda key, settings: made.append(key) or own
    room.brains.keys.set("mira", "gemini", "test-key-of-mira")
    owner(room, "@Mira @Khoa ơi")
    await ticks(room, 2)
    assert own.spoke == ["mira"] and agent.spoke == ["khoa"] and made == ["test-key-of-mira"]
    assert room.bot.usage.used_today() == 10 and room.tokens_today() == 10  # chỉ Khoa tính vào hạn mức chung
    own.says = {"mira": ["vẫn nói được"]}
    owner(room, "@Khoa @Mira còn đó không")
    await ticks(room, 3)
    assert agent.spoke == ["khoa"] and own.spoke == ["mira", "mira"]  # khoá chung hết hạn mức, Mira không bị vạ lây
    room.registry.update("mira", {"daily_tokens": 15})
    owner(room, "@Mira nữa")
    await ticks(room, 3)
    assert own.spoke == ["mira", "mira"] and len(made) == 1
    room.brains.keys.set("mira", "gemini", "")
    assert room.brains.of("mira") is agent and room.brains.blocked(room.registry.get("mira"), 0)


async def test_chatting_leaves_tokens_for_the_owner_and_for_private_work(room, agent):
    room_settings.save(room.bot.settings, {"daily_tokens": 100, "burst_limit": 30})
    agent.says = {"pylos": ["@Mira tiếp"], "mira": ["@Pylos tiếp"], "khoa": ["có"]}
    agent.verdict = {"who": ["pylos", "mira"], "when": "now", "reason": "việc"}
    owner(room, "@Pylos bắt đầu")
    await ticks(room, 20)
    talked = len(agent.spoke)
    assert 3 <= talked <= 6 and "bạn gọi thì vẫn trả lời" in room.status
    assert room.brains.background_blocked(room.registry.get("khoa"), 100) == ""
    owner(room, "@Khoa có đó không")
    await room.tick()
    assert agent.spoke[-1] == "khoa"


async def test_an_own_key_reaches_neither_the_state_file_nor_the_log(room, agent, caplog):
    import logging

    from pylos.gate.main_gate.logs.log_files import RedactFilter
    room.brains._make = lambda key, settings: agent
    room.brains.keys.set("mira", "gemini", "test-key-of-mira")
    owner(room, "@Mira ơi")
    await room.tick()
    assert "test-key" not in room._state_file.path.read_text(encoding="utf-8")
    record = logging.LogRecord("x", logging.INFO, "f", 1, "lỗi ở key=%s", ("test-key-of-mira",), None)
    RedactFilter([]).filter(record)
    assert "test-key" not in record.getMessage()


# ---------- ask_agent ----------


async def test_ask_answers_at_once_and_stays_out_of_the_group_context(room, agent):
    agent.says = {"mira": ["42"], "khoa": ["ok"]}
    assert await room.ask(MAIN_ID, "Mira", "bí mật là bao nhiêu") == {"agent": "Mira", "answer": "42", "cong_cu_da_dung": []}
    records = room.store.messages(10)
    assert [(m["from"], m["kind"]) for m in records] == [("pylos", TASK), ("mira", TASK)] and records[0]["task"] == records[1]["task"]
    owner(room, "@Khoa ơi")
    await ticks(room, 3)
    assert agent.spoke == ["mira", "khoa"] and "bí mật" not in agent.calls[-1]["text"]


async def test_ask_refuses_unknown_loops_and_too_deep(room, agent):
    assert "Không có agent" in (await room.ask(MAIN_ID, "Nobody", "x"))["error"]
    assert "đang chờ" in (await room.ask("mira", "Khoa", "x", chain=("khoa", "mira")))["error"]
    await room.ask(MAIN_ID, "Mira", "x")
    assert "ask_agent" in [t for t in agent.calls[-1]["tools"]._tools] and agent.calls[-1]["ctx"].call_agent is not None
    await room.ask("mira", "Khoa", "x", chain=(MAIN_ID, "mira"))
    assert agent.calls[-1]["ctx"].call_agent is None


async def test_ask_times_out_and_reports_errors(room, agent, monkeypatch):
    import pylos.residential.common_room.chat_room.chat_room as module
    monkeypatch.setattr(module, "ASK_TIMEOUT", 0.05)
    agent.delay = 1
    assert "chưa làm xong" in (await room.ask(MAIN_ID, "Mira", "x"))["error"]
    agent.error = RuntimeError("x")
    assert "gặp lỗi" in (await room.ask(MAIN_ID, "Mira", "x"))["error"]


async def test_the_zalo_bot_can_hand_work_to_an_agent(room, agent):
    bot = room.bot
    bot.tool_names = ["ask_agent"]
    bot.groups.set_allowed("group-1", True) if hasattr(bot.groups, "set_allowed") else None
    await bot.handle_payload(event("chào", chat_id="owner-1", from_id="owner-1", chat_type="PRIVATE"))
    await bot.drain()
    call = agent.calls[0]
    assert "Các agent khác giúp được bạn: Mira" in call["system"]
    assert await call["ctx"].call_agent("khoa", "tính 1+1") == {"agent": "Khoa", "answer": "ừ", "cong_cu_da_dung": []}
    room_settings.save(bot.settings, {"paused": True})
    await bot.handle_payload(event("chào", chat_id="owner-1", from_id="owner-1", chat_type="PRIVATE"))
    await bot.drain()
    assert "ask_agent" not in agent.calls[-1]["system"] and agent.calls[-1]["ctx"].call_agent is None


async def test_tool_is_hidden_unless_the_room_runs():
    registry = ToolRegistry(call_agent.TOOLS)
    assert registry.names() == []
    call_agent.configure(lambda: True)
    try:
        assert registry.names() == ["ask_agent"]
        assert "error" in await registry.call("ask_agent", {"ten": "Mira", "yeu_cau": "x"}, ToolContext("c", "u", "An", False))
    finally:
        call_agent.configure(lambda: False)


# ---------- nhật ký ----------


def test_store_reads_only_new_whole_lines(tmp_path):
    store = RoomStore(tmp_path)
    assert store.since(("", 0)) == ([], ("", 0))
    store.append("mira", "Mira", "một")
    records, cursor = store.since(("", 0))
    assert [r["text"] for r in records] == ["một"] and store.since(cursor) == ([], cursor)
    path = next(store.folder.glob("room_*.txt"))
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write('{"id": "x", "text": "dở')
    assert store.since(cursor) == ([], cursor)
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(' dang"}\n')
    records, cursor = store.since(cursor)
    assert [r["text"] for r in records] == ["dở dang"] and cursor == store.end()


def test_store_reads_across_days_in_order(tmp_path):
    store = RoomStore(tmp_path)
    store.folder.mkdir()
    for name, text in (("room_31-12-2026.txt", "cũ"), ("room_01-01-2027.txt", "mới")):
        (store.folder / name).write_text('{"id": "%s", "t": 1, "kind": "chat", "text": "%s"}\n' % (name, text), encoding="utf-8")
    assert [m["text"] for m in store.messages(5)] == ["cũ", "mới"] and store.end()[0] == "room_01-01-2027.txt"
    records, _ = store.since(("room_31-12-2026.txt", (store.folder / "room_31-12-2026.txt").stat().st_size))
    assert [r["text"] for r in records] == ["mới"]


# ---------- với GeminiAgent thật (client giả) ----------


async def test_real_agent_speaks_with_its_own_tools_and_leaves_a_trace(room):
    from types import SimpleNamespace

    from google.genai import types

    from pylos.lobby.office.model_calls import call_trace
    from pylos.residential.residents.pylos import GeminiAgent

    class Models:
        requests: list = []

        async def generate_content(self, *, model, contents, config):
            self.requests.append((model, config))
            content = types.Content(role="model", parts=[types.Part.from_text(text="Mira: Vàng 80 triệu, @Khoa tính thử nhé")])
            return SimpleNamespace(text=content.parts[0].text, function_calls=None, candidates=[SimpleNamespace(content=content)],
                                   usage_metadata=SimpleNamespace(total_token_count=9))

    settings = room.bot.settings
    room.bot.agent = GeminiAgent("k", "gemini-test", room.tools, client=SimpleNamespace(aio=SimpleNamespace(models=Models())))
    room.bot.agent.tracer = call_trace.CallTrace(lambda: settings)
    room.registry.update("mira", {"model": "gemini-rieng"})
    call_trace.trace_chat(ROOM_ID)
    owner(room, "@Mira giá vàng?")
    await room.tick()
    assert said(room)[-1] == ("mira", "Vàng 80 triệu, @Khoa tính thử nhé") and room.store.messages(1)[0]["to"] == ["khoa"]
    model, config = Models.requests[0]
    declared = [d.name for t in config.tools for d in t.function_declarations or []]
    assert model == "gemini-rieng" and declared == ["web_search", "remember", "my_schedule", "check_messages", "remove_fake_message"]  # không có tool lịch, không có ask_agent
    hut = settings.huts_dir / ROOM_ID
    assert [e["kind"] for e in call_trace.read_day(hut, call_trace.trace_days_of(hut)[0])] == ["agent:mira"]


async def test_an_active_project_gives_the_agents_tools_and_more_room_to_work(room, agent):
    from pylos.lobby.office.projects.repo import Projects

    owner(room, "@Khoa chào")
    await room.tick()
    assert "max_rounds" not in agent.calls[-1] and "project_write" not in agent.calls[-1]["tools"].names()
    store = Projects(room.bot.settings)
    store.create("Game", "làm game rắn")
    store.update("game", active=True)
    owner(room, "@Khoa làm đi")
    await room.tick()
    call = agent.calls[-1]
    assert "project_write" in call["tools"].names() and call["max_rounds"] == 10 and "làm game rắn" in call["system"]


async def test_a_claim_without_a_tool_is_rewritten_before_it_is_posted(room, agent):
    agent.says = {"khoa": ["Tôi đã tối ưu xong rồi", "Thật ra mình chưa làm gì"]}
    owner(room, "@Khoa sao rồi")
    await room.tick()
    assert said(room)[-1] == ("khoa", "Thật ra mình chưa làm gì") and room.store.messages(1)[0]["tokens"] == 20


async def test_an_agent_that_keeps_faking_gets_the_truth_posted_instead(room, agent):
    from pylos.gate.fence.speech_limit.claim_check import ADMIT

    agent.says = {"khoa": ["Tôi đã tối ưu xong rồi"]}
    owner(room, "@Khoa sao rồi")
    await room.tick()
    assert said(room)[-1] == ("khoa", ADMIT) and agent.spoke == ["khoa", "khoa"]


async def test_agents_see_a_picture_the_owner_sends(room, agent):
    from pylos.residential.common_room.chat_room import room_media

    name = room_media.save_image(room.bot.settings.huts_dir, "data:image/jpeg;base64,/9j/4AAQSkZJRg==")
    room.store.append("owner", "Chủ", "@Mira xem ảnh", to=["mira"], image=name)
    await room.tick()
    call = agent.calls[-1]
    assert [m.kind for m in call["media"]] == ["photo"] and "[kèm ảnh]" in call["text"]
