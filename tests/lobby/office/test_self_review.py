from __future__ import annotations

from typing import Any

from conftest import GROUP, OWNER, event
from pylos.lobby.dispatch.clock.vietnam_time import now_ms
from pylos.lobby.office.self_review import experience
from pylos.residential.residents.filter.instructions import FilterInstructions
from pylos.residential.residents.pylos import PromptBuilder


def reviewer(agent, errors: list[dict[str, Any]], verdicts: list[dict[str, Any]] | None = None):
    """`verdicts`: kết quả bước xét lại (mặc định xác nhận mọi lỗi, giữ phân tích). `calls` chỉ gồm lượt tìm lỗi."""
    calls: list[tuple[str, str]] = []

    async def review(system: str, text: str, **_: Any) -> tuple[dict[str, Any], int]:
        if '"results"' in system:
            agent.verify_calls = [*getattr(agent, "verify_calls", []), text]
            return {"results": [{"id": i + 1, "wrong": True} for i in range(9)] if verdicts is None else verdicts}, 5
        calls.append((system, text))
        return {"errors": errors}, 20

    agent.review = review
    return calls


async def say(bot, text: str, **kw: Any) -> None:
    await bot.handle_payload(event(text, **kw))
    await bot.drain()


async def test_evaluate_main_writes_experience_and_prompt_reads_it(make_bot, zalo, agent):
    bot = make_bot(EVALUATE_MESSAGES="3")
    calls = reviewer(agent, [{"line": 2, "example": "An: 1+1? Bot: 3", "analysis": "Tính sai, lần sau tính lại."}])
    bot.groups.set_allowed(GROUP, True)
    await say(bot, "/bot tin rất cũ")
    await say(bot, "/bot 1+1?")
    await say(bot, "sai rồi")
    await say(bot, "/evaluate main", from_id=OWNER)

    content = calls[0][1]
    assert "sai rồi" in content and "tin rất cũ" not in content  # chỉ EVALUATE_MESSAGES tin gần nhất
    saved = (bot.settings.workspace_dir / "experience.md").read_text(encoding="utf-8")
    assert "- Ví dụ: An: 1+1? Bot: 3" in saved and "- Phân tích: Tính sai" in saved
    assert "Đã ghi 1 lỗi mới" in zalo.texts(GROUP)[-1]
    assert "Tính sai" in PromptBuilder(bot.settings.workspace_dir).build(is_group=True, tool_names=[])

    await say(bot, "/evaluate main", from_id=OWNER)  # lỗi trùng không ghi lại
    assert (bot.settings.workspace_dir / "experience.md").read_text(encoding="utf-8") == saved
    assert "không thấy lỗi mới" in zalo.texts(GROUP)[-1]


async def test_evaluate_filter_uses_decisions_and_own_workspace(make_bot, zalo, agent):
    bot = make_bot()
    calls = reviewer(agent, [{"line": "#1", "example": "Người A hỏi mà bot im", "analysis": "Lần sau trả lời."}])
    bot.groups.set_allowed(GROUP, True)
    bot.groups.set_mode(GROUP, "all")
    await say(bot, "tối nay đi đâu")
    await say(bot, "/evaluate filter", from_id=OWNER)

    assert "[bộ lọc: bỏ qua, tầng ai" in calls[0][1]
    saved = (bot.settings.filter_workspace_dir / "experience.md").read_text(encoding="utf-8")
    assert "- Phân tích: Đáng lẽ phải trả lời: Lần sau trả lời." in saved  # chiều lỗi lấy từ quyết định đã ghi
    assert not (bot.settings.workspace_dir / "experience.md").exists()


async def test_evaluate_needs_owner_target_and_something_to_review(make_bot, zalo, agent):
    bot = make_bot()
    calls = reviewer(agent, [])
    bot.groups.set_allowed(GROUP, True)
    await say(bot, "/evaluate main")
    assert "cần quyền owner" in zalo.texts(GROUP)[-1]
    await say(bot, "/evaluate", from_id=OWNER)
    assert "/evaluate main" in zalo.texts(GROUP)[-1]
    await say(bot, "chuyện phiếm")
    await say(bot, "/evaluate main", from_id=OWNER)
    assert "chưa trả lời câu nào" in zalo.texts(GROUP)[-1]
    assert not calls


def test_entries_stay_under_200_words_and_file_is_capped(tmp_path):
    long = " ".join(["từ"] * 500)
    [(example, analysis)] = experience.parse_errors({"errors": [{"example": long, "analysis": long}, {"example": "x"}]})
    assert len(f"Ví dụ: {example} Phân tích: {analysis}".split()) < 200

    (tmp_path / "experience.md").write_text("# Tiêu đề tự viết\n", encoding="utf-8")
    for i in range(30):
        experience.add_errors(tmp_path, [(f"ví dụ {i} " + "a " * 100, "phân tích")])
    saved = experience.read_experience(tmp_path)
    assert len(saved) <= experience.MAX_FILE_CHARS
    assert saved.startswith("# Tiêu đề tự viết") and "ví dụ 29 " in saved and "ví dụ 0 " not in saved


def test_experience_comes_last_and_is_not_filter_instructions_alone(tmp_path):
    (tmp_path / "experience.md").write_text("lỗi cũ", encoding="utf-8")
    assert FilterInstructions(tmp_path).text("Pylos") == ""
    (tmp_path / "SOUL.md").write_text("chỉ dẫn", encoding="utf-8")
    assert [name for name, _ in FilterInstructions(tmp_path).docs()] == ["SOUL.md", "experience.md"]
    assert [name for name, _ in PromptBuilder(tmp_path).workspace_docs()] == ["SOUL.md", "experience.md"]


def test_history_for_review_reads_lost_memory(make_bot):
    bot = make_bot()
    lost = bot.memory.lost_dir(GROUP)
    lost.mkdir(parents=True)
    (lost / "memorydata_01-01-2026.txt").write_text('{"role": "user", "text": "hôm trước"}\n', encoding="utf-8")
    bot.memory.add_model(GROUP, "hôm nay")
    assert [r["text"] for r in bot.memory.history_for_review(GROUP, 5)] == ["hôm trước", "hôm nay"]


HOUR = 3_600_000


async def test_adapt_runs_silently_on_schedule_and_reads_only_new_messages(make_bot, zalo, agent):
    bot = make_bot()
    calls = reviewer(agent, [{"line": 2, "example": "e", "analysis": "a"}])
    bot.groups.set_allowed(GROUP, True)
    await say(bot, "/bot tin trước khi bật")
    await say(bot, "/adapt high", from_id=OWNER)
    assert "mỗi 3 giờ" in zalo.texts(GROUP)[-1]
    started = now_ms()

    await say(bot, "/bot tin mới một")
    sent = len(zalo.sent)
    await bot.reviewer.run_due(started + 2 * HOUR)
    assert not calls  # chưa tới hạn
    await bot.reviewer.run_due(started + 3 * HOUR)
    assert len(calls) == 1  # main; bộ lọc AI chưa quyết định tin nào nên không hỏi
    assert "tin mới một" in calls[0][1] and "tin trước khi bật" not in calls[0][1]
    assert len(zalo.sent) == sent  # không nhắn Zalo
    assert (bot.settings.workspace_dir / "experience.md").is_file()

    await say(bot, "/bot tin mới hai")
    await bot.reviewer.run_due(started + 6 * HOUR)
    assert "tin mới hai" in calls[1][1] and "tin mới một" not in calls[1][1]


async def test_manual_evaluate_moves_the_read_mark_and_none_turns_off(make_bot, zalo, agent):
    bot = make_bot()
    calls = reviewer(agent, [])
    bot.groups.set_allowed(GROUP, True)
    await say(bot, "/adapt low", from_id=OWNER)
    started = now_ms()
    await say(bot, "/bot đã xem bằng tay")
    await say(bot, "/evaluate main", from_id=OWNER)
    await bot.reviewer.run_due(started + 23 * HOUR)
    assert len(calls) == 1
    await bot.reviewer.run_due(started + 24 * HOUR)
    assert len(calls) == 1  # không có tin mới sau lần /evaluate

    await say(bot, "/adapt none", from_id=OWNER)
    await say(bot, "/bot sau khi tắt")
    await bot.reviewer.run_due(started + 999 * 24 * HOUR)
    assert len(calls) == 1
    await say(bot, "/adapt high")
    assert "cần quyền owner" in zalo.texts(GROUP)[-1]


async def test_adapt_reads_every_new_message_in_batches_and_waits_for_budget(make_bot, agent, monkeypatch):
    bot = make_bot()
    calls = reviewer(agent, [])
    monkeypatch.setattr(experience, "MAX_TRANSCRIPT_CHARS", 200)
    bot.reviewer.state.set_level(GROUP, "medium", 1)
    for i in range(6):
        bot.memory.add_model(GROUP, f"câu trả lời số {i} " + "x" * 60)

    monkeypatch.setattr(bot, "_over_budget", lambda: True)
    await bot.reviewer.run_due(now_ms())
    assert not calls
    monkeypatch.setattr(bot, "_over_budget", lambda: False)
    await bot.reviewer.run_due(now_ms())
    seen = "".join(content for _, content in calls)
    assert len(calls) > 1 and all(f"câu trả lời số {i}" in seen for i in range(6))


async def test_explain_records_the_owners_mistake(make_bot, zalo, agent):
    bot = make_bot()
    bot.groups.set_allowed(GROUP, True)
    calls = reviewer(agent, [{"example": "Bot nói dài", "analysis": "Trả lời ngắn hơn."}])
    await say(bot, '/evaluate main explain "Trả Lời quá DÀI"', from_id=OWNER)
    assert "Trả Lời quá DÀI" in calls[0][1]  # giữ nguyên hoa thường
    assert "Trả lời ngắn hơn." in (bot.settings.workspace_dir / "experience.md").read_text(encoding="utf-8")
    assert "Đã ghi vào experience.md (main)" in zalo.texts(GROUP)[-1]

    async def broken(*_: Any, **__: Any):
        raise RuntimeError("AI hỏng")

    agent.review = broken
    await say(bot, "/evaluate filter explain “Đừng chen vào chuyện người khác”", from_id=OWNER)
    saved = (bot.settings.filter_workspace_dir / "experience.md").read_text(encoding="utf-8")
    assert "- Phân tích: Đừng chen vào chuyện người khác\n" in saved  # AI lỗi vẫn ghi nguyên lời

    await say(bot, "/evaluate main explain", from_id=OWNER)
    assert "Dùng /evaluate" in zalo.texts(GROUP)[-1]


async def test_command_after_bot_tag_is_recognised(make_bot, zalo, agent):
    bot = make_bot()
    zalo.self_name = "Pylos Bot"  # trả lời tin của bot: Zalo tự chèn @tên bot vào đầu
    bot.groups.set_allowed(GROUP, True)
    calls = reviewer(agent, [{"example": "e", "analysis": "Hai giọng phải khác nhau."}])
    await say(bot, '@Pylos Bot /evaluate main explain "hai giọng quá giống nhau"', from_id=OWNER)

    assert "hai giọng quá giống nhau" in calls[0][1]
    assert "Đã ghi vào experience.md (main)" in zalo.texts(GROUP)[-1]
    assert not agent.calls  # không bị coi là tin chat


def test_explain_reads_the_messages_around_the_quoted_one():
    records = [{"role": "user", "name": "An", "text": f"tin {i}.", "t": i} for i in range(100)]
    records[20] = {"role": "model", "text": "Lila: ừ đúng.\n\nNox: xem phim quá liều rồi.", "t": 20}
    _, content = experience.build_explain_prompt("main", records, "", "hai giọng giống nhau",
                                                 "Nox: xem phim quá liều rồi.", recent=5)
    nearby = content.split("## Các tin quanh tin được dẫn")[1].split("## Chỉ dẫn")[0]
    assert "tin 10." in nearby and "Lila: ừ đúng" in nearby and "tin 26." in nearby
    assert "tin 9." not in content and "tin 27." not in content
    assert "tin 99." in content  # vẫn có các tin gần đây
    assert experience.around_quote(records, "không có câu này") == []


def test_filter_prompts_cover_missed_replies_as_well_as_intrusions():
    records = [{"role": "user", "name": "Thanh", "text": "để t kể m nghe", "t": 1,
                "filter": {"passed": False, "stage": "ai", "reason": "kể chuyện"}}]
    explain, _ = experience.build_explain_prompt("filter", records, "", "sao không trả lời")
    review, _ = experience.build_prompt("filter", records, "", "")
    for system in (explain, review):
        assert "Đáng lẽ phải trả lời:" in system and "Đáng lẽ phải im:" in system
    assert "đừng mặc định là trợ lý đã trả lời thừa" in explain
    assert "Đáng lẽ" not in experience.build_explain_prompt("main", records, "", "x")[0]


def row(uid, name, text, *, passed=False, stage="ai", to=(), t=0, reason=""):
    return {"role": "user", "uid": uid, "name": name, "text": text, "t": t * 1000, "to": list(to),
            "filter": {"passed": passed, "stage": stage, "reason": reason}}


def test_review_transcript_is_numbered_and_says_who_talks_to_whom():
    records = [row("u1", "An", "thủ đô Úc?", passed=True), {"role": "model", "text": "Canberra", "t": 1, "to": ["u1"]},
               row("u2", "Bình", "đi đá banh ko", to=["u1"])]
    _, content = experience.build_prompt("filter", records, "", "")
    assert "An → trợ lý?: thủ đô Úc?" in content and "Trợ lý → An: Canberra" in content and "Bình → An: đi đá banh" in content
    assert "\n#1 [" in content and "\n#3 [" in content


def test_errors_that_do_not_match_the_chat_are_dropped():
    records = [row("u1", "An", "a", passed=True), row("u1", "An", "b"), {"role": "model", "text": "c", "t": 0},
               row("u1", "An", "d", stage="rule"), row("u1", "An", "e", stage="mode_default")]
    def found(target, **error):
        return experience.check_errors(target, records, {"errors": [{"example": "x", "analysis": "y", **error}]})
    assert not found("filter") and not found("filter", line=99) and not found("filter", line=3)
    assert not found("filter", line=1, analysis="Đáng lẽ phải trả lời: y")  # tin này đã được cho qua
    assert found("filter", line=1)[0].analysis == "Đáng lẽ phải im: y"
    assert found("filter", line=2)[0].analysis == "Đáng lẽ phải trả lời: y"
    assert found("filter", line=4)[0].by_rule and not found("filter", line=5)
    assert found("main", line=3) and not found("main", line=1)


def test_suspects_point_at_missed_calls_switches_and_complaints():
    records = [row("u1", "An", "còn New Zealand?", t=0), row("u1", "An", "bot ơi còn New Zealand?", passed=True, stage="rule", t=20),
               {"role": "model", "text": "Wellington", "t": 25_000}, row("u1", "An", "đi, mấy giờ", passed=True, t=40),
               {"role": "model", "text": "Giờ gì?", "t": 45_000}, row("u1", "An", "ai hỏi m", to=["u2"], t=60)]
    assert [i for i, _ in experience.suspects("filter", records)] == [0, 3]
    assert [i for i, _ in experience.suspects("main", records)] == [4]


def test_suspects_check_the_line_right_before_each_ai_decision():
    bot_line = {"role": "model", "text": "Canberra", "t": 5_000, "to": ["u1"]}
    records = [bot_line, row("u1", "An", "còn New Zealand?", t=10), row("u2", "Bình", "đá banh ko", t=20),
               row("u1", "An", "đi, mấy giờ", passed=True, t=30)]
    assert [i for i, _ in experience.suspects("filter", records)] == [1, 3]


async def test_second_look_drops_wrong_findings_and_fixes_the_reason(make_bot, zalo, agent):
    bot = make_bot()
    bot.groups.set_allowed(GROUP, True)
    errors = [{"line": 2, "example": "một", "analysis": "lý do sai"}, {"line": 4, "example": "hai", "analysis": "oan"}]
    reviewer(agent, errors, [{"id": 1, "wrong": True, "analysis": "Nhầm người nghe."}, {"id": 2, "wrong": False}])
    await say(bot, "/bot câu một")
    await say(bot, "/bot câu hai")
    await say(bot, "/evaluate main", from_id=OWNER)
    saved = (bot.settings.workspace_dir / "experience.md").read_text(encoding="utf-8")
    assert "Nhầm người nghe." in saved and "lý do sai" not in saved and "oan" not in saved
    assert "Đã ghi 1 lỗi mới" in zalo.texts(GROUP)[-1] and "câu một" in agent.verify_calls[0]


async def test_rule_mistakes_are_reported_but_not_written(make_bot, zalo, agent):
    bot = make_bot()
    bot.groups.set_allowed(GROUP, True)
    bot.groups.set_mode(GROUP, "all")
    reviewer(agent, [{"line": 2, "example": "x", "analysis": "Luật chặn nhầm."}])
    await say(bot, "tối nay đi đâu")
    await say(bot, "haha")
    await say(bot, "/evaluate filter", from_id=OWNER)
    assert not (bot.settings.filter_workspace_dir / "experience.md").exists()
    assert "luật trong code" in zalo.texts(GROUP)[-1] and "Luật chặn nhầm." in zalo.texts(GROUP)[-1]
