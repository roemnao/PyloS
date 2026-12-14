from datetime import date

import pytest

from pylos.lobby.dispatch.shared import long_term_memory as ltm
from pylos.lobby.dispatch.shared.long_term_memory import LongTermMemory, MemoryError_


@pytest.fixture
def memory(tmp_path):
    return LongTermMemory(tmp_path, today=lambda: date(2026, 12, 14))


def test_append_only_and_safe_to_run_twice(memory):
    assert memory.append_term("g1", "ban công nghệ", ["bcn", "ban"], "đội làm web của nhóm", "Thanh")
    first = memory.path("g1", "glossary").read_text(encoding="utf-8")
    assert memory.append_term("g1", "ban công nghệ", ["bcn"], "đội làm web của nhóm", "Phúc") is False
    assert memory.append_term("g1", "bcn", [], "đội làm web và bot", "Phúc")
    text = memory.path("g1", "glossary").read_text(encoding="utf-8")
    assert text.startswith(first) and "Đính chính" in text and text.startswith("---\nname: glossary\n")
    assert memory.catalog("g1")[0][0] == "glossary"
    assert memory.catalog("g2") == []


def test_find_terms_matches_aliases_and_keeps_vietnamese_marks(memory):
    memory.append_term("g1", "ban công nghệ", ["bcn", "ban"], "đội làm web", "Thanh")
    assert memory.find_terms("g1", "mai BCN họp không") == ["ban công nghệ"]
    assert memory.find_terms("g1", "bạn ơi, bcnx") == []


def test_read_clips_oldest_entries_and_skips_files_without_description(memory):
    memory.append_term("g1", "cũ", [], "x" * 200, "A")
    memory.append_term("g1", "mới", [], "y" * 50, "A")
    (memory.folder("g1") / "nhap.md").write_text("không có phần mô tả", encoding="utf-8")
    [(name, body)] = memory.read("g1", ["glossary", "nhap"], limit=200)
    assert name == "glossary" and "## mới" in body and "## cũ" not in body
    assert "## cũ" in memory.path("g1", "glossary").read_text(encoding="utf-8")


def test_daily_limit_and_input_cleanup(memory):
    with pytest.raises(MemoryError_):
        memory.append_term("g1", "  ", [], "x", "A")
    memory.append_term("g1", "## a\n---", [], "dòng 1\n## giả <!-- ẩn -->", "A")
    text = memory.path("g1", "glossary").read_text(encoding="utf-8")
    assert "\n## giả" not in text and "<!--" not in text
    for i in range(ltm.MAX_PER_DAY - 1):
        memory.append_term("g1", f"t{i}", [], "n", "A")
    with pytest.raises(MemoryError_):
        memory.append_term("g1", "thừa", [], "n", "A")
