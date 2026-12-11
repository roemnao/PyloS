from __future__ import annotations

import json

from conftest import GROUP, event

from pylos.residential.residents.pylos import ToolContext
from pylos.lobby.office.agent_tools.read_chat_memory import _read
from pylos.lobby.dispatch.shared.storage import MemoryDataStore


async def send(bot, payload) -> None:
    await bot.handle_payload(payload)
    await bot.drain()


def lines(bot, chat_id=GROUP):
    return [json.loads(x) for x in bot.memory.path(chat_id).read_text(encoding="utf-8").splitlines()]


async def test_every_message_logged_but_only_passed_ones_reach_session(make_bot, agent, zalo):
    bot = make_bot(ALLOWED_CHAT_IDS=GROUP)
    bot.groups.set_mode(GROUP, "all")  # chế độ all: tin không gọi tên mới được hỏi AI
    await send(bot, event("tối nay đi ăn lẩu nhé", name="Bình"))  # AI: không nhờ bot
    await send(bot, event("haha", name="An"))                      # quy tắc: cảm thán
    agent.filter_reply = True
    await send(bot, event("tóm tắt giúp mình kế hoạch tối nay"))  # AI: nhờ bot
    await send(bot, event("/bot cảm ơn"))                          # quy tắc: /bot

    records = lines(bot)
    assert [(r["role"], r.get("text")) for r in records] == [
        ("user", "tối nay đi ăn lẩu nhé"), ("user", "haha"),
        ("user", "tóm tắt giúp mình kế hoạch tối nay"), ("model", "trả lời"),
        ("user", "/bot cảm ơn"), ("model", "trả lời"),
    ]
    assert [r["filter"]["stage"] for r in records if r["role"] == "user"] == ["ai", "rule", "ai", "rule"]
    assert [r["filter"]["passed"] for r in records if r["role"] == "user"] == [False, False, True, True]

    session = bot.history.recent(GROUP, 50)
    assert [(r["role"], r["text"]) for r in session] == [
        ("user", "tóm tắt giúp mình kế hoạch tối nay"), ("model", "trả lời"), ("user", "cảm ơn"), ("model", "trả lời"),
    ]
    assert bot.stats.today()["filter_pass"] == 2 and bot.stats.today()["filter_block"] == 2
    assert bot.usage.used_today() >= 10  # token của bộ lọc AI cũng được tính


async def test_not_allowed_chat_is_not_logged(make_bot):
    bot = make_bot()
    await send(bot, event("bí mật", chat_id="lạ"))
    assert not bot.memory.path("lạ").exists()


def test_store_trims_when_over_keep(tmp_path):
    store = MemoryDataStore(tmp_path, keep=3)
    for i in range(7):
        store.add_model("c", f"tin {i}")
    assert [r["text"] for r in store.recent("c", 10)] == ["tin 4", "tin 5", "tin 6"]


def test_tool_reads_only_own_chat_and_filters_keyword(tmp_path):
    store = MemoryDataStore(tmp_path / "huts")
    decision = {"passed": False, "stage": "ai", "reason": ""}
    store.add_user("g1", msg_id="1", uid="u", name="Bình", text="7h tối hẹn ở quán Lẩu", is_text=True, decision=decision)
    store.add_user("g1", msg_id="2", uid="u", name="An", text="ok", is_text=True, decision=decision)
    store.add_user("g2", msg_id="3", uid="u", name="Lan", text="nhóm khác", is_text=True, decision=decision)

    res = _read({}, ToolContext("g1", "u", "An", False, huts_dir=tmp_path / "huts"))
    assert res["count"] == 2 and all("nhóm khác" not in m for m in res["messages"])
    res = _read({"tu_khoa": "lau"}, ToolContext("g1", "u", "An", False, huts_dir=tmp_path / "huts"))
    assert res["count"] == 1 and "Bình: 7h tối hẹn ở quán Lẩu" in res["messages"][0]
    assert "error" in _read({}, ToolContext("g1", "u", "An", False, None, None))


# ---------- memorydata theo ngày, tóm tắt và lost_memory ----------

from datetime import date  # noqa: E402

import pytest  # noqa: E402

from pylos.lobby.dispatch.shared.data_stores import clip_words  # noqa: E402

DAY1, DAY2, DAY3 = date(2026, 12, 10), date(2026, 12, 11), date(2026, 12, 12)
DECISION = {"passed": False, "stage": "ai", "reason": ""}


class Clock:
    def __init__(self, day: date) -> None:
        self.day = day

    def __call__(self) -> date:
        return self.day


def say(store, chat, text, name="Bình"):
    store.add_user(chat, msg_id=None, uid="u", name=name, text=text, is_text=True, decision=DECISION)


def write_old(huts, chat, name, texts):
    hut = huts / chat
    hut.mkdir(parents=True, exist_ok=True)
    (hut / name).write_text("".join(json.dumps({"t": 1796886000000, "role": "user", "name": "Bình", "text": t,
                                                "type": "text"}, ensure_ascii=False) + "\n" for t in texts),
                            encoding="utf-8")
    return hut / name


def test_file_is_named_after_the_day_and_recent_reads_unarchived_days(tmp_path):
    clock = Clock(DAY1)
    store = MemoryDataStore(tmp_path, today=clock)
    say(store, "g1", "hôm qua")
    assert store.path("g1").name == "memorydata_10-12-2026.txt"
    clock.day = DAY2
    say(store, "g1", "hôm nay")
    assert store.path("g1").name == "memorydata_11-12-2026.txt"
    assert [p.name for p in store.old_files("g1")] == ["memorydata_10-12-2026.txt"]
    assert [r["text"] for r in store.recent("g1", 5)] == ["hôm qua", "hôm nay"]  # chưa cất thì vẫn đọc được
    assert [r["text"] for r in store.recent("g1", 1)] == ["hôm nay"]


def test_archive_puts_summary_on_top_and_moves_old_day_to_lost_memory(tmp_path):
    clock = Clock(DAY1)
    store = MemoryDataStore(tmp_path, today=clock)
    say(store, "g1", "7h tối hẹn quán Lẩu")
    clock.day = DAY2
    say(store, "g1", "ok đi")
    plan = store.archive_plan("g1")
    assert plan.previous == "" and "Bình: 7h tối hẹn quán Lẩu" in plan.text and "ok đi" not in plan.text
    moved = store.archive("g1", plan, "Bình hẹn 7h tối ở quán Lẩu")

    assert [p.relative_to(tmp_path / "g1").as_posix() for p in moved] == ["lost_memory/memorydata_10-12-2026.txt"]
    head, *rest = [json.loads(x) for x in store.path("g1").read_text(encoding="utf-8").splitlines()]
    assert head["role"] == "summary" and head["text"] == "Bình hẹn 7h tối ở quán Lẩu"
    assert head["from"] == ["memorydata_10-12-2026.txt"] and [r["text"] for r in rest] == ["ok đi"]
    assert store.old_files("g1") == [] and store.archive_plan("g1") is None
    assert [r["text"] for r in store.recent("g1", 50)] == ["ok đi"]  # lost_memory không được đọc, tóm tắt không phải tin
    assert store.summary("g1") == "Bình hẹn 7h tối ở quán Lẩu"


def test_next_summary_includes_previous_one(tmp_path):
    clock = Clock(DAY1)
    store = MemoryDataStore(tmp_path, today=clock)
    say(store, "g1", "tin ngày 1")
    clock.day = DAY2
    say(store, "g1", "tin ngày 2")
    store.archive("g1", store.archive_plan("g1"), "TÓM TẮT 1")
    clock.day = DAY3
    say(store, "g1", "tin ngày 3")
    plan = store.archive_plan("g1")
    assert plan.previous == "TÓM TẮT 1" and "tin ngày 2" in plan.text and "Tóm tắt trước đó:\nTÓM TẮT 1" in plan.prompt()
    store.archive("g1", plan, "TÓM TẮT 2")
    assert store.summary("g1") == "TÓM TẮT 2"
    assert sorted(p.name for p in store.lost_dir("g1").iterdir()) == ["memorydata_10-12-2026.txt", "memorydata_11-12-2026.txt"]


def test_crash_after_summary_only_moves_the_file(tmp_path, monkeypatch):
    from pylos.lobby.dispatch.shared import data_stores

    clock = Clock(DAY1)
    store = MemoryDataStore(tmp_path, today=clock)
    say(store, "g1", "tin ngày 1")
    clock.day = DAY2
    say(store, "g1", "tin ngày 2")
    plan = store.archive_plan("g1")

    def crash(*_):
        raise OSError("tắt máy")

    monkeypatch.setattr(data_stores.shutil, "move", crash)  # ghi tóm tắt xong thì "tắt", chưa chuyển file
    with pytest.raises(OSError):
        store.archive("g1", plan, "TÓM TẮT")
    monkeypatch.undo()
    again = store.archive_plan("g1")
    assert again.text == "" and again.previous == "TÓM TẮT"  # đã tóm tắt rồi: không gọi AI lại
    store.archive("g1", again, again.previous)
    assert store.old_files("g1") == [] and store.summary("g1") == "TÓM TẮT"
    assert [r["text"] for r in store.recent("g1", 9)] == ["tin ngày 2"]


def test_legacy_memorydata_txt_is_archived_under_its_last_day(tmp_path):
    store = MemoryDataStore(tmp_path, today=Clock(DAY2))
    write_old(tmp_path, "g1", "memorydata.txt", ["tin kiểu cũ"])  # t = 10/12/2026 giờ Việt Nam
    say(store, "g1", "tin mới")
    assert [p.name for p in store.old_files("g1")] == ["memorydata.txt"]
    plan = store.archive_plan("g1")
    assert "tin kiểu cũ" in plan.text
    store.archive("g1", plan, "cũ")
    assert [p.name for p in store.lost_dir("g1").iterdir()] == ["memorydata_10-12-2026.txt"]
    assert not (tmp_path / "g1" / "memorydata.txt").exists()


def test_same_name_in_lost_memory_gets_a_number(tmp_path):
    store = MemoryDataStore(tmp_path, today=Clock(DAY2))
    write_old(tmp_path, "g1", "memorydata_10-12-2026.txt", ["a"])
    (tmp_path / "g1" / "lost_memory").mkdir()
    (tmp_path / "g1" / "lost_memory" / "memorydata_10-12-2026.txt").write_text("đã có\n", encoding="utf-8")
    store.archive("g1", store.archive_plan("g1"), None)
    assert sorted(p.name for p in store.lost_dir("g1").iterdir()) == [
        "memorydata_10-12-2026.txt", "memorydata_10-12-2026_2.txt"]
    assert (tmp_path / "g1" / "lost_memory" / "memorydata_10-12-2026.txt").read_text(encoding="utf-8") == "đã có\n"


def test_empty_old_file_is_moved_without_summary_and_today_file_is_created(tmp_path):
    store = MemoryDataStore(tmp_path, today=Clock(DAY2))
    (tmp_path / "g1").mkdir()
    (tmp_path / "g1" / "memorydata_10-12-2026.txt").write_text("", encoding="utf-8")
    plan = store.archive_plan("g1")
    assert plan.text == "" and plan.previous == ""
    store.archive("g1", plan, None)
    assert store.path("g1").is_file() and store.path("g1").read_text(encoding="utf-8") == ""
    assert store.summary("g1") == "" and store.old_files("g1") == []


def test_trim_keeps_summary_line(tmp_path):
    store = MemoryDataStore(tmp_path, keep=3, today=Clock(DAY2))
    write_old(tmp_path, "g1", "memorydata_10-12-2026.txt", ["cũ"])
    say(store, "g1", "tin 0")
    store.archive("g1", store.archive_plan("g1"), "TÓM TẮT")
    for i in range(1, 8):
        store.add_model("g1", f"tin {i}")
    assert store.summary("g1") == "TÓM TẮT"
    # vượt keep*2 dòng thì cắt còn keep tin (tin 0-2 bị bỏ), dòng tóm tắt vẫn ở đầu
    assert [r["text"] for r in store.recent("g1", 10)] == ["tin 3", "tin 4", "tin 5", "tin 6", "tin 7"]


def test_summary_input_is_capped(tmp_path):
    store = MemoryDataStore(tmp_path, today=Clock(DAY2))
    write_old(tmp_path, "g1", "memorydata_10-12-2026.txt", [f"tin số {i}" for i in range(500)])
    plan = store.archive_plan("g1", max_chars=1000)
    assert len(plan.text) <= 1000 and plan.text.endswith("tin số 499") and plan.text.startswith("[")


def test_clip_words():
    assert clip_words("một hai ba bốn", 2) == "một hai…"
    assert clip_words("  một hai  ", 5) == "một hai"
    assert clip_words("một\nhai", 0) == "một\nhai"


def test_tool_returns_previous_days_summary(tmp_path):
    from pylos.lobby.dispatch.shared import data_stores

    huts = tmp_path / "huts"
    write_old(huts, "g1", "memorydata_01-01-2020.txt", ["chuyện năm xưa"])
    store = MemoryDataStore(huts)  # hôm nay thật
    say(store, "g1", "tin hôm nay")
    store.archive("g1", store.archive_plan("g1"), "Năm 2020 Bình kể chuyện xưa")
    res = _read({}, ToolContext("g1", "u", "An", False, huts_dir=huts))
    assert res["tom_tat_ngay_truoc"] == "Năm 2020 Bình kể chuyện xưa"
    assert res["count"] == 1 and "tin hôm nay" in res["messages"][0]
    assert data_stores.SUMMARY_ROLE not in json.dumps(res["messages"])


# ---------- bot tự cất memorydata ngày cũ ----------

async def test_bot_summarizes_old_day_after_first_message(make_bot, agent, tmp_path):
    bot = make_bot(ALLOWED_CHAT_IDS=GROUP, MEMORY_SUMMARY_WORDS="3")
    huts = bot.settings.huts_dir
    write_old(huts, GROUP, "memorydata_01-01-2020.txt", ["7h tối hẹn quán Lẩu"])
    agent.summary_text = "Bình hẹn 7h tối ở quán Lẩu"
    await send(bot, event("haha", name="An"))

    (prompt, words), = agent.summaries
    assert words == 3 and "Bình: 7h tối hẹn quán Lẩu" in prompt and "haha" not in prompt
    assert bot.memory.summary(GROUP) == "Bình hẹn 7h…"  # cắt đúng 3 từ
    assert (huts / GROUP / "lost_memory" / "memorydata_01-01-2020.txt").is_file()
    assert [r["text"] for r in lines(bot)[1:]] == ["haha"]
    assert bot.usage.used_today() >= 7  # token tóm tắt tính vào hạn mức ngày

    await send(bot, event("haha", name="An"))
    assert len(agent.summaries) == 1  # không còn file cũ: không gọi lại


async def test_bot_without_old_file_or_with_zero_words_does_not_call_ai(make_bot, agent):
    bot = make_bot(ALLOWED_CHAT_IDS=GROUP)
    await send(bot, event("haha", name="An"))
    assert not getattr(agent, "summaries", [])

    bot = make_bot(ALLOWED_CHAT_IDS=GROUP, MEMORY_SUMMARY_WORDS="0")
    write_old(bot.settings.huts_dir, GROUP, "memorydata_01-01-2020.txt", ["a"])
    await send(bot, event("haha", name="An"))
    assert not getattr(agent, "summaries", [])
    assert bot.memory.old_files(GROUP) == [] and bot.memory.summary(GROUP) == ""


async def test_bot_keeps_old_file_when_summary_fails_then_gives_up(make_bot, agent, monkeypatch):
    bot = make_bot(ALLOWED_CHAT_IDS=GROUP)
    old = write_old(bot.settings.huts_dir, GROUP, "memorydata_01-01-2020.txt", ["a"])
    agent.summary_error = RuntimeError("503")
    await send(bot, event("haha", name="An"))
    assert old.is_file() and len(agent.summaries) == 1
    await send(bot, event("haha", name="An"))
    assert len(agent.summaries) == 1  # chưa tới lúc thử lại

    monkeypatch.setattr(bot, "SUMMARY_RETRY_SECONDS", 0)
    bot._archive_failures[GROUP] = (bot._archive_failures[GROUP][0], 0.0)
    await send(bot, event("haha", name="An"))  # lỗi lần 2: vẫn giữ
    assert old.is_file() and len(agent.summaries) == 2
    await send(bot, event("haha", name="An"))  # lỗi lần 3: cất file, không có tóm tắt cũ để giữ
    assert not old.exists() and len(agent.summaries) == 3
    assert (bot.settings.huts_dir / GROUP / "lost_memory" / "memorydata_01-01-2020.txt").is_file()
    assert GROUP not in bot._archive_failures
