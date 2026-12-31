from types import SimpleNamespace

from pylos.gate.fence.speech_limit.room_coordinator import lines
from pylos.residential.common_room.chat_room.chat_room import used_tools


def test_evidence_comes_from_tool_steps():
    steps = [SimpleNamespace(name="tim_web", result={"answer": "x"}), SimpleNamespace(name="tao_tai_lieu", result={"error": "x"})]
    assert used_tools(steps) == ["tim_web", "tao_tai_lieu (lỗi)"]


def test_history_shows_evidence():
    rows = [{"name": "Mira", "text": "tôi đã gửi", "tools": []}, {"name": "Chủ", "text": "ừ"}]
    assert lines(rows, 5) == "Mira: tôi đã gửi [hệ thống ghi nhận: không dùng công cụ nào]\nChủ: ừ"
