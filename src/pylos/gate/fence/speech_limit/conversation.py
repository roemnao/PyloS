"""Ai đang nói chuyện với ai: để bot không chen vào cuộc trò chuyện của người khác.

Mỗi tin ghi vào memorydata kèm `to` = những người tin đó nhắm tới (người: @tag, quote, gọi tên "Bình ơi"; bot: người được
trả lời). Từ đó:
  - called_people(...)         người được gọi tên trong tin, không cần @tag
  - addressees(msg, called)    người tin này đang nói với (trừ chính người gửi)
  - talking_to_others(...)     người gửi đang trong một cuộc trao đổi giữa người với người (và bot chưa xen vào) -> lý do chặn
  - describe(...)              đoạn "ai đang nói với ai" đưa cho bộ lọc AI
  - transcript(...)            các tin gần đây dạng "[A → B] nội dung"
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


def _with_bot(recent: list[dict[str, Any]]) -> dict[str, int]:
    """{uid: vị trí lần cuối người đó nói với bot hoặc được bot trả lời}."""
    last: dict[str, int] = {}
    for index, record in enumerate(recent):
        if record.get("role") == "model":
            last[_answered(recent, index)] = index
        elif (record.get("filter") or {}).get("passed"):
            last[str(record.get("uid"))] = index
    return last


def _links(recent: list[dict[str, Any]], now: int, self_id: str) -> list[tuple[int, str, str, int]]:
    """(vị trí, người nói, người được nói tới, giờ) của các tin người nói với người (không phải bot) trong cửa sổ.

    Gồm cả cuộc nói chuyện KHÔNG tag/quote: hai người thay phiên nhau A, B, A liền nhau thì A và B đang nói chuyện với
    nhau, tính từ sau lần cuối bot dính vào MỘT TRONG HAI người đó. Người thứ ba hỏi bot xen giữa không làm đứt mạch này."""
    links = []
    turns: list[tuple[int, int, str, int]] = []  # (vị trí đầu, vị trí cuối, uid, giờ) mỗi lượt; tin liên tiếp gộp làm một
    for index, record in enumerate(recent):
        if record.get("role") != "user" or not record.get("uid") or now - int(record.get("t") or 0) > WINDOW_MS:
            continue
        uid, at = str(record["uid"]), int(record.get("t") or 0)
        targets = [str(t) for t in record.get("to") or [] if str(t) not in (self_id, uid)]
        links += [(index, uid, target, at) for target in targets]
        if (record.get("filter") or {}).get("passed"):
            continue  # nói với bot, không phải một lượt của cuộc trò chuyện giữa người với người
        if turns and turns[-1][2] == uid:
            turns[-1] = (turns[-1][0], index, uid, at)
        else:
            turns.append((index, index, uid, at))
    with_bot = _with_bot(recent)
    for (first, _, a, _), (_, _, b, _), (_, end, c, at) in zip(turns, turns[1:], turns[2:]):
        if a == c and b != self_id and first > max(with_bot.get(a, -1), with_bot.get(b, -1)):
            links.append((end, a, b, at))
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
    rows = [*recent, {"role": "user", "uid": msg.from_id, "name": msg.from_name, "t": now}]
    mine = [(i, a, b) for i, a, b, _ in _links(rows, now, self_id) if msg.from_id in (a, b)]
    if not mine:
        return ""
    index, speaker, target = mine[-1]
    other = target if speaker == msg.from_id else speaker
    bot_at = _with_bot(recent).get(msg.from_id, -1)
    if last_answer(recent)[1] == msg.from_id and last_answer(recent)[0] > index:
        return ""  # bot đã xen vào và trả lời người này sau đó: tin tiếp theo có thể là hỏi tiếp bot, để AI xét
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
    lines, before = [], 0
    for record in records:
        at = int(record.get("t") or 0)
        if before and at - before >= GAP_MS:
            lines.append(f"(... {(at - before) // 60_000} phút sau ...)")
        before = at or before
        who = "Trợ lý" if record.get("role") == "model" else str(record.get("name") or "?")
        target = aimed_at(record, known)
        kind = str(record.get("type") or "text")
        label = "" if kind == "text" else _KIND_LABELS.get(kind, "[sticker/tệp]") + " "
        text = " ".join(str(record.get("text") or "").split())[:LINE_CHARS]
        lines.append(f"[{who} → {target}] {label}{text}".rstrip() if target else f"[{who}] {label}{text}".rstrip())
    return "\n".join(lines)
