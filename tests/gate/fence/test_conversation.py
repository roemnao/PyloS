from __future__ import annotations

import pytest

from pylos.gate.fence.speech_limit.conversation import addressees, called_people, describe, transcript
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


PEOPLE = {"u1": "An", "u2": "Lê Văn Bình", "u3": "Phúc Xo", "u4": "Tuấn Anh", "u5": "Bot Máy hút bụi"}


@pytest.mark.parametrize("text, uids", [
    ("Bình ơi mai đi không", ["u2"]), ("mai đi không binh oi", ["u2"]), ("ê Phúc, xem này", ["u3"]), ("ê phúc", ["u3"]),
    ("anh ơi cho hỏi", []), ("tuấn anh ơi", ["u4"]), ("Bình nói đúng mà", []), ("trời ơi", []), ("bình thường thôi", []),
])
def test_called_people_needs_a_clear_call(text, uids):
    assert called_people(text, PEOPLE, "u1") == uids


def passed(record):
    record["filter"] = {"passed": True}
    return record


async def test_turning_from_the_bot_to_a_person_by_name(flt, agent):
    agent.filter_reply = True
    recent = [passed(human("u1", "An", "thủ đô Úc?", ago_s=30)), {**bot_reply(20), "to": ["u1"]}]
    d = await flt.decide(msg("Bình ơi mai đi không"), mode="all", over_budget=False, recent=recent, members=PEOPLE)
    assert (d.passed, d.stage) == (False, "rule") and "Bình" in d.reason
    # Các tin sau đó, không tag ai, vẫn thuộc cuộc nói chuyện với Bình.
    recent.append(human("u1", "An", "Bình ơi mai đi không", to=["u2"], ago_s=10))
    assert not (await decide(flt, msg("sân cũ nha"), recent)).passed
    assert not (await decide(flt, msg("ok mấy giờ", uid="u2", name="Lê Văn Bình"), recent)).passed
    assert agent.classify_calls == []


async def test_third_person_asking_the_bot_does_not_break_a_dialogue(flt, agent):
    agent.filter_reply = True
    recent = [human("u1", "An", "mai đi đâu", ago_s=60), human("u2", "Bình", "chưa biết", ago_s=50),
              passed(human("u3", "Chi", "bot ơi mấy giờ rồi", ago_s=40)), {**bot_reply(30), "to": ["u3"]}]
    d = await decide(flt, msg("đi Đà Lạt không"), recent)
    assert (d.passed, d.stage) == (False, "rule") and "Bình" in d.reason


async def test_being_called_while_talking_with_the_bot_is_left_to_the_ai(flt, agent):
    agent.filter_reply = True
    recent = [passed(human("u1", "An", "thủ đô Úc?", ago_s=30)), {**bot_reply(25), "to": ["u1"]},
              human("u2", "Bình", "đi không", to=["u1"], ago_s=10)]
    assert (await decide(flt, msg("còn New Zealand?"), recent)).stage == "ai"
    sent = agent.classify_calls[-1]
    assert "[An → trợ lý] thủ đô Úc?" in sent and "[Trợ lý → An] trả lời" in sent and "[Bình → An] đi không" in sent


async def test_ai_saying_the_listener_is_a_person_overrides_reply_true(flt, agent):
    async def classify(system, text, **_):
        return {"to": "Bình", "reply": True, "reason": "x"}, 5
    agent.classify = classify
    d = await flt.decide(msg("đi, mấy giờ"), mode="all", over_budget=False, recent=[], members=PEOPLE)
    assert not d.passed and d.as_record()["to"] == "Bình"
    assert "[An → Bình?] đi" in transcript([{"role": "user", "uid": "u1", "name": "An", "text": "đi",
                                             "filter": d.as_record()}], {}, ME)


@pytest.mark.parametrize("text, asks_ai", [
    ("con bot này ngu vãi", True), ("hỏi bot thử", True), ("ủa bot nó đâu rồi", True), ("bot nó hỏng rồi", True), ("thử hỏi bot", True),
    ("bot ơi mai mấy giờ", False), ("bot mai mấy giờ thi", False), ("viết code cho t đi bot", False), ("@Roemnao là gì", False),
])
async def test_talking_about_the_bot_is_judged_but_calling_it_is_not(flt, agent, text, asks_ai):
    agent.filter_reply = False
    d = await decide(flt, msg(text))
    assert (d.stage, d.passed) == (("ai", False) if asks_ai else ("rule", True))
    if asks_ai:
        assert "nhắc tên trợ lý" in agent.classify_calls[-1]
        agent.filter_error = RuntimeError("down")
        assert (await decide(flt, msg(text))).passed  # AI lỗi: giữ như trước, có tên là gọi
        assert (await flt.decide(msg(text), mode="default", over_budget=False, recent=[])).passed


async def test_a_member_whose_name_contains_the_bot_name_is_not_the_bot(flt):
    d = await flt.decide(msg("@Bot Máy hút bụi dậy chưa", mentions=["u5"]), mode="all", over_budget=False, recent=[], members=PEOPLE)
    assert not d.passed


async def test_prompt_warns_when_the_message_was_sent_before_the_answer_appeared(flt, agent):
    recent = [passed(human("u1", "An", "thủ đô Úc?", ago_s=30)), {**bot_reply(-5), "to": ["u1"]}]
    await decide(flt, msg("ủa đâu rồi"), recent)
    assert "TRƯỚC khi câu trả lời đó hiện ra" in agent.classify_calls[-1]


async def test_prompt_points_at_the_line_right_before_and_at_member_names(flt, agent):
    recent = [passed(human("u1", "An", "thủ đô Úc?", ago_s=30)), {**bot_reply(25), "to": ["u1"]}, human("u2", "Bình", "đi không")]
    await flt.decide(msg("đi, rủ Phúc Xo luôn"), mode="all", over_budget=False, recent=recent, members=PEOPLE)
    sent = agent.classify_calls[-1]
    assert "Tin ngay trước tin mới là của Bình" in sent and "trùng tên thành viên Phúc Xo" in sent
    await decide(flt, msg("còn New Zealand?"), recent[:2])
    assert "Tin ngay trước" not in agent.classify_calls[-1] and "trùng tên" not in agent.classify_calls[-1]


async def chat(flt, talk):
    """Chạy cả cuộc nói chuyện qua bộ lọc như khi bot chạy thật; trả về [(uid, bot có trả lời không)]."""
    recent, result, t = [], [], now_ms() - len(talk) * 8000
    for i, (uid, text) in enumerate(talk):
        t += 8000
        m = to_incoming(f"m{i}", uid, text, {"dName": PEOPLE[uid], "ts": str(t)}, "g1", True, ME)
        d = await flt.decide(m, mode="all", over_budget=False, recent=list(recent), members=PEOPLE)
        recent.append({"role": "user", "uid": uid, "name": PEOPLE[uid], "text": text, "t": t, "to": m.mentions,
                       "filter": d.as_record()})
        if d.passed:
            recent.append({"role": "model", "text": "...", "t": t + 2000, "to": [uid]})
        result.append(d.passed)
    return result, recent


async def test_one_wrong_guess_does_not_make_the_bot_follow_the_person_forever(flt, agent):
    """Lỗi cũ: AI đoán nhầm một tin là bot dính luôn vào cuộc nói chuyện của An và Bình, trả lời từng tin một."""
    agent.filter_reply = True  # trường hợp xấu nhất: AI luôn nói "có"
    passed_, _ = await chat(flt, [("u1", "bot ơi thủ đô Úc là gì"), ("u2", "ê tối đi đá banh ko"), ("u1", "đi, mấy giờ"),
                                  ("u2", "8h nha"), ("u1", "sân nào"), ("u2", "sân cũ"), ("u1", "rủ thêm ai không")])
    assert passed_[0] and passed_[3:] == [False] * 4


async def test_follow_ups_with_the_bot_are_still_answered(flt, agent):
    agent.filter_reply = True
    passed_, _ = await chat(flt, [("u1", "bot ơi thủ đô Úc là gì"), ("u1", "còn New Zealand"), ("u1", "dân số bao nhiêu"),
                                  ("u1", "haha"), ("u1", "thế còn Fiji")])
    assert passed_ == [True, True, True, False, True]


async def test_the_listener_named_by_the_ai_blocks_the_next_message_without_ai(flt, agent):
    async def classify(system, text, **_):
        agent.classify_calls.append(text)
        return {"to": "Bình", "reply": False, "reason": "x"}, 5
    agent.classify = classify
    passed_, recent = await chat(flt, [("u1", "bot ơi thủ đô Úc là gì"), ("u1", "tối đi đá banh không ta")])
    calls = len(agent.classify_calls)
    d = await flt.decide(msg("sân cũ nha"), mode="all", over_budget=False, recent=recent, members=PEOPLE)
    assert (d.passed, d.stage) == (False, "rule") and "Bình" in d.reason and len(agent.classify_calls) == calls


async def test_a_guessed_answer_is_not_shown_to_the_ai_as_evidence(flt, agent):
    agent.filter_reply = True
    await chat(flt, [("u1", "bot ơi thủ đô Úc là gì"), ("u2", "tối rảnh không ta"), ("u1", "để coi lịch đã")])
    sent = agent.classify_calls[-1]
    assert "[An → trợ lý]" in sent and "[Bình] tối rảnh" in sent.replace("Lê Văn ", "") and "có thể đã chen nhầm" in sent


async def test_naming_the_bot_inside_a_dialogue_counts_as_talking_to_it(flt, agent):
    agent.filter_reply = True
    passed_, _ = await chat(flt, [("u1", "tối đi đâu"), ("u2", "chưa biết"), ("u1", "hỏi bot nó gợi ý chỗ nào"), ("u1", "chỗ nào gần thôi")])
    assert passed_[2:] == [True, True]
