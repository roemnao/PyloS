from __future__ import annotations

import pytest

from pylos.gate.fence.speech_limit.conversation import addressees, describe
from pylos.gate.fence.speech_limit.message_filter import MessageFilter
from pylos.gate.main_gate.zalo.personal_account import to_incoming
from pylos.lobby.dispatch.clock.vietnam_time import now_ms

from conftest import FakeAgent, make_settings

ME = "me-1"


def msg(text, *, uid="u1", name="An", mentions=None, quote_owner=None):
    obj = {"dName": name, "ts": str(now_ms())}
    if mentions:
        obj["mentions"] = [{"uid": m} for m in mentions]
    if quote_owner:
        obj["quote"] = {"ownerId": quote_owner, "fromD": "Bình", "msg": "tin cũ"}
    return to_incoming(f"m{now_ms()}", uid, text, obj, "g1", True, ME)


def human(uid, name, text, to=(), ago_s=10):
    return {"role": "user", "uid": uid, "name": name, "text": text, "t": now_ms() - ago_s * 1000, "to": list(to),
            "filter": {"passed": False}}


def bot_reply(ago_s=5):
    return {"role": "model", "text": "trả lời", "t": now_ms() - ago_s * 1000}


@pytest.fixture
def agent():
    return FakeAgent()


@pytest.fixture
def flt(tmp_path, agent):
    return MessageFilter(make_settings(tmp_path), agent, lambda: (ME, "Roemnao"))


async def decide(f, m, recent=()):
    return await f.decide(m, mode="all", over_budget=False, recent=list(recent))


def test_addressees_are_mentions_and_quote_owner_but_not_sender_or_all():
    m = msg("hi", mentions=["u2", "-1", "u1"], quote_owner="u3")
    assert addressees(m) == ["u2", "u3"]


async def test_quoting_another_person_is_blocked_without_ai(flt, agent):
    agent.filter_reply = True
    d = await decide(flt, msg("đúng rồi đó", quote_owner="u2"))
    assert (d.passed, d.stage) == (False, "rule")
    assert "Bình" in d.reason and agent.classify_calls == []


async def test_sender_in_live_dialogue_with_a_person_is_not_interrupted(flt, agent):
    agent.filter_reply = True
    recent = [human("u2", "Bình", "mai đi đâu?", to=["u1"], ago_s=40), human("u1", "An", "đi Đà Lạt", to=["u2"], ago_s=20)]
    d = await decide(flt, msg("còn m thì sao"), recent)
    assert (d.passed, d.stage) == (False, "rule")
    assert "Bình" in d.reason and agent.classify_calls == []


async def test_the_other_person_of_the_dialogue_is_also_protected(flt, agent):
    agent.filter_reply = True
    recent = [human("u1", "An", "mai đi đâu?", to=["u2"], ago_s=20)]
    d = await decide(flt, msg("đi Đà Lạt", uid="u2", name="Bình"), recent)
    assert (d.passed, d.stage) == (False, "rule")


async def test_calling_the_bot_still_wins(flt):
    recent = [human("u2", "Bình", "mai đi đâu?", to=["u1"])]
    d = await decide(flt, msg("bot ơi mai thời tiết Đà Lạt sao", ), recent)
    assert d.passed and d.stage == "rule"


async def test_old_dialogue_expires(flt, agent):
    agent.filter_reply = True
    recent = [human("u2", "Bình", "mai đi đâu?", to=["u1"], ago_s=600)]
    d = await decide(flt, msg("thủ đô Úc là gì"), recent)
    assert (d.passed, d.stage) == (True, "ai")


async def test_after_the_bot_answered_the_sender_the_ai_decides(flt, agent):
    agent.filter_reply = True
    asked = human("u1", "An", "thủ đô Úc?", ago_s=30)
    asked["filter"] = {"passed": True}
    recent = [human("u2", "Bình", "mai đi đâu?", to=["u1"], ago_s=60), asked, bot_reply()]
    d = await decide(flt, msg("còn New Zealand?"), recent)
    assert (d.passed, d.stage) == (True, "ai")


async def test_unrelated_person_is_not_blocked(flt, agent):
    agent.filter_reply = True
    recent = [human("u2", "Bình", "mai đi đâu?", to=["u3"])]
    d = await decide(flt, msg("thủ đô Úc là gì"), recent)
    assert (d.passed, d.stage) == (True, "ai")


async def test_ai_prompt_lists_who_talks_to_whom(flt, agent):
    agent.filter_reply = False
    recent = [human("u2", "Bình", "mai đi đâu?", to=["u3"]), human("u3", "Chi", "đi Huế", to=["u2"])]
    await decide(flt, msg("tối nay ăn gì"), recent)
    assert "đừng chen vào" in agent.classify_calls[-1] and "Bình <-> Chi" in agent.classify_calls[-1]
    assert describe([], now_ms(), ME) == ""


async def test_back_and_forth_without_tag_or_quote_is_a_dialogue(flt, agent):
    agent.filter_reply = True
    recent = [human("u1", "An", "mai đi đâu", ago_s=40), human("u2", "Bình", "chưa biết", ago_s=25)]
    d = await decide(flt, msg("đi Đà Lạt không"), recent)  # An, Bình, rồi An: đang nói chuyện
    assert (d.passed, d.stage) == (False, "rule") and "Bình" in d.reason
    assert agent.classify_calls == []


async def test_single_message_before_is_not_yet_a_dialogue(flt, agent):
    agent.filter_reply = True
    d = await decide(flt, msg("thủ đô Úc là gì"), [human("u2", "Bình", "chưa biết", ago_s=25)])
    assert (d.passed, d.stage) == (True, "ai")


async def test_bot_involvement_resets_the_implicit_dialogue(flt, agent):
    agent.filter_reply = True
    asked = human("u1", "An", "thủ đô Úc?", ago_s=50)
    asked["filter"] = {"passed": True}
    recent = [asked, bot_reply(ago_s=45), human("u2", "Bình", "hay đó", ago_s=25)]
    d = await decide(flt, msg("còn New Zealand?"), recent)
    assert (d.passed, d.stage) == (True, "ai")


async def test_implicit_dialogue_is_listed_for_the_ai(flt, agent):
    agent.filter_reply = False
    recent = [human("u2", "Bình", "mai đi đâu", ago_s=40), human("u3", "Chi", "Huế", ago_s=25), human("u2", "Bình", "ok", ago_s=10)]
    await decide(flt, msg("tối nay ăn gì", uid="u4", name="Dũng"), recent)
    assert "Bình <-> Chi" in agent.classify_calls[-1]
