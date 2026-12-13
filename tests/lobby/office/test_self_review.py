from __future__ import annotations

from typing import Any

from conftest import GROUP, OWNER, event
from pylos.lobby.office.self_review import experience
from pylos.residential.residents.filter.instructions import FilterInstructions
from pylos.residential.residents.pylos import PromptBuilder


def reviewer(agent, errors: list[dict[str, str]]):
    calls: list[tuple[str, str]] = []

    async def review(system: str, text: str, **_: Any) -> tuple[dict[str, Any], int]:
        calls.append((system, text))
        return {"errors": errors}, 20

    agent.review = review
    return calls


async def say(bot, text: str, **kw: Any) -> None:
    await bot.handle_payload(event(text, **kw))
    await bot.drain()


async def test_evaluate_main_writes_experience_and_prompt_reads_it(make_bot, zalo, agent):
    bot = make_bot(EVALUATE_MESSAGES="3")
    calls = reviewer(agent, [{"example": "An: 1+1? Bot: 3", "analysis": "Tính sai, lần sau tính lại."}])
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
    calls = reviewer(agent, [{"example": "Hai người nói chuyện, bot chen vào", "analysis": "Không chen vào."}])
    bot.groups.set_allowed(GROUP, True)
    bot.groups.set_mode(GROUP, "all")
    await say(bot, "tối nay đi đâu")
    await say(bot, "/evaluate filter", from_id=OWNER)

    assert "[bộ lọc: bỏ qua, tầng ai" in calls[0][1]
    assert (bot.settings.filter_workspace_dir / "experience.md").is_file()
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
