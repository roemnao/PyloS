"""Ai đang nói chuyện với ai: để bot không chen vào cuộc trò chuyện của người khác.

Mỗi tin ghi vào memorydata kèm `to` = những người tin đó nhắm tới (người: @tag, quote, gọi tên "Bình ơi"; bot: người được
trả lời). Từ đó:
  - called_people(...)         người được gọi tên trong tin, không cần @tag
  - addressees(msg, called)    người tin này đang nói với (trừ chính người gửi)
  - talking_to_others(...)     người gửi đang trong một cuộc trao đổi giữa người với người (và bot chưa xen vào) -> lý do chặn
  - describe(...)              đoạn "ai đang nói với ai" đưa cho bộ lọc AI
  - transcript(...)            các tin gần đây dạng "[A → B] nội dung"
  - with_bot(...)              tin nào CHẮC là nói với bot, câu nào của bot là đáp đúng chỗ

Bot chỉ được coi là đang nói chuyện với ai khi có bằng chứng: họ gọi bot, quote bot, hoặc hỏi tiếp ngay sau câu bot vừa trả
lời họ. Tin chỉ do bộ lọc AI đoán "chắc là hỏi bot" giữa lúc người khác đang nói thì không tính: nếu tính, một lần đoán
nhầm xoá mất dấu vết hai người đang nói với nhau và bot cứ thế trả lời mãi.
"""

from __future__ import annotations

import re
import time
from typing import Any, Iterable

from pylos.gate.fence.speech_limit.text_fold import fold
from pylos.gate.main_gate.zalo import IncomingMessage
from pylos.lobby.dispatch.shared.data_stores import aimed_at, people_in

WINDOW_MS = 3 * 60 * 1000  # một cuộc trao đổi coi như còn đang diễn ra trong 3 phút sau tin cuối
GAP_MS = 5 * 60 * 1000  # im lặng từng này thì ghi rõ trong ngữ cảnh: tin sau thường là chuyện khác
LINE_CHARS = 300
# Từ hay đứng trước "ơi" nhưng không chỉ đích danh ai, dù có người tên trùng (Tuấn Anh, Bà Tám...).
_NOT_NAMES = {"anh", "em", "chi", "ban", "may", "cau", "troi", "ba", "ong", "co", "chu", "me", "bo", "bac", "nguoi", "nha",
              "minh", "con", "be", "oi", "bot", "all"}
# Cười / cảm thán ngay sau câu của bot là phản ứng với bot, không phải mở một cuộc nói chuyện.
_REACTION = re.compile(r"(ha|he|hi|hj|hu|kk|k|lol|wow)*")
_KIND_LABELS = {"photo": "[ảnh]", "video": "[video]", "voice": "[ghi âm]", "file": "[tệp]"}


def aliases(name: str) -> set[str]:
    """Các cách gọi một người: cả tên, tên cuối, hai chữ cuối; tên hai chữ thì cả chữ đầu ("Phúc Xo" -> "phúc")."""
    words = re.findall(r"\w+", fold(name))
    if not words:
        return set()
    found = {" ".join(words), words[-1], " ".join(words[-2:])}
    if len(words) == 2:
        found.add(words[0])
    return {a for a in found if len(a) > 1 and a not in _NOT_NAMES}


def named_people(text: str, names: dict[str, str], sender: str) -> list[str]:
    """Tên những thành viên có tên trùng một chữ trong tin: chỉ để gợi ý cho bộ lọc AI, chưa chắc là gọi họ."""
    folded = fold(text)
    return list(dict.fromkeys(
        name for uid, name in names.items() if uid != sender and (words := re.findall(r"\w+", fold(name)))
        and any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", folded) for w in {" ".join(words), words[-1]})))


def called_people(text: str, names: dict[str, str], sender: str) -> list[str]:
    """uid những người được gọi rõ ràng bằng tên: "Bình ơi ...", "ê Bình, ...". Chỉ nhắc tên giữa câu thì không tính."""
    folded = fold(text)
    found = []
    for uid, name in names.items():
        if uid == sender:
            continue
        for alias in aliases(name):
            a = re.escape(alias)
            if re.search(rf"(?<!\w){a}\s+(oi+|ei+)(?!\w)", folded) or re.match(rf"\W*(e+|hey|alo)\s+{a}\s*([,.!:]|$)", folded):
                found.append(uid)
                break
    return found


def addressees(msg: IncomingMessage, called: Iterable[str] = ()) -> list[str]:
    """uid những người tin này nhắm tới: người được @tag (trừ @All), chủ tin được quote, người được gọi tên (`called`);
    không gồm người gửi."""
    found = [m for m in msg.mentions if m and m != "-1"]
    if msg.quote is not None and msg.quote.owner_id:
        found.append(msg.quote.owner_id)
    return [u for u in dict.fromkeys([*found, *called]) if u != msg.from_id]


def _answered(recent: list[dict[str, Any]], index: int) -> str:
    """uid người mà câu của bot ở vị trí `index` trả lời. Bản ghi cũ không có `to`: người gần nhất được bot nhận trước đó."""
    to = recent[index].get("to")
    if to:
        return str(to[0])
    return next((str(r.get("uid") or "") for r in reversed(recent[:index])
                 if r.get("role") == "user" and (r.get("filter") or {}).get("passed")), "")


def last_answer(recent: list[dict[str, Any]]) -> tuple[int, str]:
    """(vị trí, uid người được trả lời) của câu gần nhất bot nói; (-1, "") nếu không có."""
    for index in range(len(recent) - 1, -1, -1):
        if recent[index].get("role") == "model":
            return index, _answered(recent, index)
    return -1, ""


def _is_reaction(recent: list[dict[str, Any]], index: int) -> bool:
    if index == 0 or recent[index - 1].get("role") != "model" or str(recent[index].get("type") or "text") != "text":
        return False
    return bool(_REACTION.fullmatch(re.sub(r"[\W_]+", "", fold(str(recent[index].get("text") or "")))))


def with_bot(recent: list[dict[str, Any]], self_id: str = "") -> set[int]:
    """Vị trí các tin chắc là nói với bot và các câu bot đáp lại chúng.

    Tin bộ lọc AI cho qua chỉ chắc khi nó hỏi tiếp ngay sau câu bot trả lời chính người đó, hoặc lúc đó không có ai khác
    đang nói. Câu bot chen vào vì đoán (không chắc) coi như không có khi xét tin sau."""
    sure: set[int] = set()
    answered: dict[str, bool] = {}  # uid -> tin gần nhất được bot nhận của họ có chắc không
    before: tuple[str, str, int] | None = None  # (vai, uid người nói / người được trả lời, giờ) của tin gần nhất đáng kể
    earlier: tuple[str, str, int] | None = None  # như trên, nhưng không phải của người vừa nói
    for index, record in enumerate(recent):
        at = int(record.get("t") or 0)
        if record.get("role") == "model":
            uid = _answered(recent, index)
            if answered.get(uid, True):
                sure.add(index)
                before = earlier = ("model", uid, at)
            continue
        uid, decision = str(record.get("uid") or ""), record.get("filter") or {}
        if not uid or _is_reaction(recent, index):
            continue
        if before is not None and before[:2] != ("user", uid):
            earlier = before
        if decision.get("passed"):
            guessed = (decision.get("stage") == "ai" and not decision.get("named")
                       and not (self_id and self_id in map(str, record.get("to") or [])))
            certain = (not guessed or earlier is None or at - earlier[2] > WINDOW_MS or earlier[:2] == ("model", uid))
            answered[uid] = certain
            if certain:
                sure.add(index)
        before = ("user", uid, at)
    return sure


def _last_with_bot(recent: list[dict[str, Any]], self_id: str) -> dict[str, int]:
    """{uid: vị trí lần cuối người đó chắc chắn nói với bot hoặc được bot đáp đúng chỗ}."""
    last: dict[str, int] = {}
    for index in sorted(with_bot(recent, self_id)):
        record = recent[index]
        last[_answered(recent, index) if record.get("role") == "model" else str(record.get("uid"))] = index
    return last


def _guessed_listener(record: dict[str, Any], names: dict[str, str]) -> str:
    """uid người mà bộ lọc AI bảo tin này nói với; rỗng nếu không rõ hoặc không phải một người trong nhóm."""
    decision = record.get("filter") or {}
    to = fold(str(decision.get("to") or "")) if decision.get("stage") == "ai" and not decision.get("passed") else ""
    if not to:
        return ""
    found = [u for u, name in names.items() if u != str(record.get("uid")) and (to == fold(name) or to in aliases(name))]
    return found[0] if len(found) == 1 else ""


def _alternations(turns: list[tuple[int, str, int]]) -> list[tuple[tuple[int, str], str, int, int]]:
    """((vị trí đầu, A), B, vị trí cuối, giờ) mỗi chỗ hai người nói luân phiên A, B, A; tin liên tiếp của một người gộp làm một."""
    merged: list[tuple[int, int, str, int]] = []
    for index, uid, at in turns:
        if merged and merged[-1][2] == uid:
            merged[-1] = (merged[-1][0], index, uid, at)
        else:
            merged.append((index, index, uid, at))
    return [((first, a), b, end, at) for (first, _, a, _), (_, _, b, _), (_, end, c, at) in zip(merged, merged[1:], merged[2:])
            if a == c]


def _links(recent: list[dict[str, Any]], now: int, self_id: str,
           names: dict[str, str] | None = None) -> list[tuple[int, str, str, int]]:
    """(vị trí, người nói, người được nói tới, giờ) của các tin người nói với người (không phải bot) trong cửa sổ.

    Gồm cả cuộc nói chuyện KHÔNG tag/quote: hai người thay phiên nhau A, B, A liền nhau thì A và B đang nói chuyện với
    nhau, tính từ sau lần cuối MỘT TRONG HAI người đó chắc chắn nói với bot (xem with_bot). Người thứ ba hỏi bot, hay bot
    tự chen vào vì đoán nhầm, không làm đứt mạch này. Tin bộ lọc AI đã bảo là nói với một người cũng tính là nói với họ."""
    names = {**(names or {}), **people_in(recent)}
    sure = with_bot(recent, self_id)
    links: set[tuple[int, str, str, int]] = set()
    turns: list[tuple[int, str, int]] = []  # (vị trí, uid, giờ) các tin không chắc là nói với bot
    for index, record in enumerate(recent):
        if record.get("role") != "user" or not record.get("uid") or now - int(record.get("t") or 0) > WINDOW_MS:
            continue
        uid, at = str(record["uid"]), int(record.get("t") or 0)
        targets = [str(t) for t in record.get("to") or [] if str(t) not in (self_id, uid)]
        if not targets and (guess := _guessed_listener(record, names)) and guess != self_id:
            targets = [guess]
        links.update((index, uid, target, at) for target in targets)
        if index not in sure and not _is_reaction(recent, index):
            turns.append((index, uid, at))
    last = _last_with_bot(recent, self_id)
    # Tin AI đoán là hỏi bot có thể là một lượt nói với người kia, cũng có thể đúng là người thứ ba hỏi bot: xét cả hai cách.
    for rows in (turns, [t for t in turns if not (recent[t[0]].get("filter") or {}).get("passed")]):
        for a, b, end, at in _alternations(rows):
            if b != self_id and a[0] > max(last.get(a[1], -1), last.get(b, -1)):
                links.add((end, a[1], b, at))
    return sorted(links)


def talking_to_others(msg: IncomingMessage, recent: list[dict[str, Any]], self_id: str,
                      names: dict[str, str] | None = None) -> str:
    """Lý do chặn nếu tin (không gọi bot) thuộc cuộc nói chuyện giữa người gửi và một người khác; rỗng nếu không."""
    names = {**(names or {}), **people_in(recent)}
    if msg.quote is not None and msg.quote.owner_id not in ("", self_id, msg.from_id):
        return f"trả lời tin của {msg.quote.name or names.get(msg.quote.owner_id) or 'người khác'}, không gọi bot"
    called = [u for u in called_people(msg.text or "", names, msg.from_id) if u != self_id]
    if called:
        return f"gọi {names[called[0]]}, không gọi bot"
    now = msg.date_ms or int(time.time() * 1000)
    # Tin đang xét cũng là một lượt nói: A, B rồi A (đang xét) là A và B đang nói chuyện dù không tag.
    rows = [*recent, {"role": "user", "uid": msg.from_id, "name": msg.from_name, "text": msg.text or "", "t": now}]
    mine = [(i, a, b) for i, a, b, _ in _links(rows, now, self_id, names) if msg.from_id in (a, b)]
    if not mine:
        return ""
    index, speaker, target = mine[-1]
    other = target if speaker == msg.from_id else speaker
    bot_at = _last_with_bot(recent, self_id).get(msg.from_id, -1)
    if bot_at > index:
        return ""  # sau đó người này đã nói với bot: tin tiếp theo có thể là hỏi tiếp bot, để AI xét
    if speaker != msg.from_id and bot_at >= 0 and now - int(recent[bot_at].get("t") or 0) <= WINDOW_MS:
        return ""  # đang hỏi bot thì có người khác gọi: tin này có thể cho bên nào cũng được, để AI xét
    return f"đang nói chuyện với {names.get(other, 'người khác')}, không gọi bot"


def describe(recent: list[dict[str, Any]], now: int, self_id: str) -> str:
    """Các cuộc trao đổi người-với-người còn diễn ra, mỗi cặp một dòng; rỗng nếu không có."""
    names = people_in(recent)
    latest: dict[tuple[str, str], int] = {}
    for _, speaker, target, t in _links(recent, now, self_id):
        pair = tuple(sorted((speaker, target)))
        latest[pair] = max(latest.get(pair, 0), t)
    lines = [f"- {names.get(a, 'người khác')} <-> {names.get(b, 'người khác')} (tin cuối cách đây {max(0, now - t) // 60_000} phút)"
             for (a, b), t in sorted(latest.items(), key=lambda kv: kv[1])]
    return "\n".join(lines)


def transcript(records: list[dict[str, Any]], names: dict[str, str], self_id: str) -> str:
    """Mỗi tin một dòng "[A → B] nội dung" (B: người nghe, nếu biết); quãng im lặng dài được ghi rõ."""
    known = {**names, **people_in(records)}
    if self_id:
        known[self_id] = "trợ lý"
    sure = with_bot(records, self_id)
    lines, before = [], 0
    for index, record in enumerate(records):
        at = int(record.get("t") or 0)
        if before and at - before >= GAP_MS:
            lines.append(f"(... {(at - before) // 60_000} phút sau ...)")
        before = at or before
        who = "Trợ lý" if record.get("role") == "model" else str(record.get("name") or "?")
        target = aimed_at(record, known)
        if index not in sure:
            if record.get("role") == "model":
                target = f"{target}, tự đoán nên có thể đã chen nhầm" if target else ""
            elif (record.get("filter") or {}).get("passed"):
                target = ""  # chỉ là AI đoán: đừng để lần đoán trước thành bằng chứng cho lần sau
        kind = str(record.get("type") or "text")
        label = "" if kind == "text" else _KIND_LABELS.get(kind, "[sticker/tệp]") + " "
        text = " ".join(str(record.get("text") or "").split())[:LINE_CHARS]
        lines.append(f"[{who} → {target}] {label}{text}".rstrip() if target else f"[{who}] {label}{text}".rstrip())
    return "\n".join(lines)
