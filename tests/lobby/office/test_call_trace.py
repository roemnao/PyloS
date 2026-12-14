import json
from datetime import date, timedelta
from types import SimpleNamespace

from google.genai import types

from pylos.lobby.office.model_calls import call_trace
from pylos.lobby.office.model_calls.call_trace import CallTrace, call_kind, serialize_contents, trace_chat, trace_message

TODAY = date(2026, 12, 14)


def _trace(tmp_path, **changes):
    settings = SimpleNamespace(**{"huts_dir": tmp_path, "gemini_trace": True, "trace_days": 3, **changes})
    return CallTrace(lambda: settings, today=lambda: TODAY)


def test_records_call_with_prompt_stored_once(tmp_path):
    trace = _trace(tmp_path)
    trace_chat("g1")
    trace_message("m1", "An: chào")
    trace.record(kind="filter", model="m", system="SYS", contents="câu hỏi", ms=5)
    with call_kind("profile"):
        trace.record(kind="filter", model="m", system="SYS", contents="câu hỏi")
    hut = tmp_path / "g1"
    entries = call_trace.read_day(hut, "14-12-2026")
    assert [e["kind"] for e in entries] == ["filter", "profile"]
    assert entries[0]["message"] == "An: chào" and entries[0]["contents"][0]["parts"] == [{"text": "câu hỏi"}]
    assert len(list((hut / call_trace.PROMPTS_DIR).iterdir())) == 1
    assert call_trace.read_system(hut, entries[0]["system_sha"]) == "SYS"
    assert call_trace.trace_days_of(hut) == ["14-12-2026"]


def test_tokens_are_split_by_kind(tmp_path):
    usage = SimpleNamespace(total_token_count=130, prompt_token_count=90, tool_use_prompt_token_count=10,
                            thoughts_token_count=20, candidates_token_count=10)
    trace_chat("g1")
    _trace(tmp_path).record(kind="reply", model="m", system="", contents="a",
                            response=SimpleNamespace(usage_metadata=usage, candidates=None, text="ok"))
    entry = call_trace.read_day(tmp_path / "g1", "14-12-2026")[0]
    assert [entry[k] for k in ("input_tokens", "thinking_tokens", "output_tokens", "tokens")] == [100, 20, 10, 130]


def test_media_bytes_are_not_stored():
    content = types.Content(role="user", parts=[types.Part.from_bytes(data=b"x" * 10, mime_type="image/png")])
    turns = serialize_contents([content])
    assert turns == [{"role": "user", "parts": [{"media": "image/png, 10 byte"}]}]
    json.dumps(turns)


def test_off_or_unknown_chat_records_nothing(tmp_path):
    trace_chat("g1")
    _trace(tmp_path, gemini_trace=False).record(kind="reply", model="m", system="", contents="a")
    trace_chat("")
    _trace(tmp_path).record(kind="reply", model="m", system="", contents="a")
    assert not list(tmp_path.iterdir())


def test_old_days_are_pruned_when_a_new_day_starts(tmp_path):
    hut = tmp_path / "g1"
    hut.mkdir()
    old, kept = hut / call_trace.trace_name(TODAY - timedelta(days=3)), hut / call_trace.trace_name(TODAY - timedelta(days=2))
    old.write_text("{}\n", encoding="utf-8")
    kept.write_text("{}\n", encoding="utf-8")
    trace_chat("g1")
    _trace(tmp_path).record(kind="reply", model="m", system="", contents="a")
    assert not old.exists() and kept.exists()
