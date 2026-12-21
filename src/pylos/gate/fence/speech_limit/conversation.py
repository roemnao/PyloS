"""Ai đang nói chuyện với ai: để bot không chen vào cuộc trò chuyện của người khác.

Mỗi tin của người ghi vào memorydata kèm `to` = những người tin đó nhắm tới (@tag, quote tin của họ). Từ đó:
  - addressees(msg)            người tin này đang nói với (trừ chính người gửi)
  - talking_to_others(...)     người gửi đang trong một cuộc trao đổi giữa người với người (và bot chưa xen vào) -> lý do chặn
  - describe(...)              đoạn "ai đang nói với ai" đưa cho bộ lọc AI
"""

from __future__ import annotations

import time
from typing import Any

from pylos.gate.main_gate.zalo import IncomingMessage

WINDOW_MS = 3 * 60 * 1000  # một cuộc trao đổi coi như còn đang diễn ra trong 3 phút sau tin cuối


def addressees(msg: IncomingMessage) -> list[str]:
    """uid những người tin này nhắm tới: người được @tag (trừ @All) và chủ tin được quote; không gồm người gửi."""
    found = [m for m in msg.mentions if m and m != "-1"]
    if msg.quote is not None and msg.quote.owner_id:
        found.append(msg.quote.owner_id)
    return [u for u in dict.fromkeys(found) if u != msg.from_id]


def _names(recent: list[dict[str, Any]]) -> dict[str, str]:
    return {str(r["uid"]): str(r.get("name") or r["uid"]) for r in recent if r.get("role") == "user" and r.get("uid")}


def _links(recent: list[dict[str, Any]], now: int, self_id: str) -> list[tuple[int, str, str, int]]:
    """(vị trí, người nói, người được nói tới, giờ) của các tin người nói với người (không phải bot) trong cửa sổ.

    Gồm cả cuộc nói chuyện KHÔNG tag/quote: sau lần cuối bot dính vào (bot trả lời, hoặc tin được bot nhận), nếu hai người
    thay phiên nhau A, B, A (hay B, A, B) liền nhau thì A và B đang nói chuyện với nhau."""
    links = []
    for index, record in enumerate(recent):
        if record.get("role") != "user" or now - int(record.get("t") or 0) > WINDOW_MS:
            continue
        for target in record.get("to") or []:
            if str(target) != self_id and str(target) != str(record.get("uid")):
                links.append((index, str(record.get("uid")), str(target), int(record.get("t") or 0)))
    boundary = max((i for i, r in enumerate(recent)
                    if r.get("role") == "model" or (r.get("filter") or {}).get("passed")), default=-1)
    turns: list[tuple[int, str, int]] = []  # (vị trí, uid, giờ) mỗi lượt nói; tin liên tiếp của một người gộp làm một
    for index in range(boundary + 1, len(recent)):
        record = recent[index]
        if record.get("role") != "user" or not record.get("uid") or now - int(record.get("t") or 0) > WINDOW_MS:
            continue
        uid = str(record["uid"])
        if turns and turns[-1][1] == uid:
            turns[-1] = (index, uid, int(record.get("t") or 0))
        else:
            turns.append((index, uid, int(record.get("t") or 0)))
    for k in range(2, len(turns)):
        if turns[k][1] == turns[k - 2][1] and turns[k - 1][1] not in (turns[k][1], self_id):
            links.append((turns[k][0], turns[k][1], turns[k - 1][1], turns[k][2]))
    return links


def _bot_spoke_to(recent: list[dict[str, Any]], after: int, uid: str) -> bool:
    """Sau vị trí `after`, bot có vừa trả lời đúng người `uid` không (người gần nhất được bot nhận trước câu trả lời)."""
    for index in range(len(recent) - 1, after, -1):
        if recent[index].get("role") != "model":
            continue
        asker = next((str(r.get("uid")) for r in reversed(recent[:index])
                      if r.get("role") == "user" and (r.get("filter") or {}).get("passed")), "")
        return asker == uid
    return False


def talking_to_others(msg: IncomingMessage, recent: list[dict[str, Any]], self_id: str) -> str:
    """Lý do chặn nếu tin (không gọi bot) thuộc cuộc nói chuyện giữa người gửi và một người khác; rỗng nếu không."""
    names = _names(recent)
    if msg.quote is not None and msg.quote.owner_id not in ("", self_id, msg.from_id):
        return f"trả lời tin của {msg.quote.name or names.get(msg.quote.owner_id) or 'người khác'}, không gọi bot"
    now = msg.date_ms or int(time.time() * 1000)
    # Tin đang xét cũng là một lượt nói: A, B rồi A (đang xét) là A và B đang nói chuyện dù không tag.
    recent = [*recent, {"role": "user", "uid": msg.from_id, "name": msg.from_name, "t": now}]
    mine = [(i, a, b) for i, a, b, _ in _links(recent, now, self_id) if msg.from_id in (a, b)]
    if not mine:
        return ""
    index, speaker, target = mine[-1]
    other = target if speaker == msg.from_id else speaker
    if _bot_spoke_to(recent, index, msg.from_id):
        return ""  # bot đã xen vào và trả lời người này sau đó: tin tiếp theo có thể là hỏi tiếp bot, để AI xét
    return f"đang nói chuyện với {names.get(other, 'người khác')}, không gọi bot"


def describe(recent: list[dict[str, Any]], now: int, self_id: str) -> str:
    """Các cuộc trao đổi người-với-người còn diễn ra, mỗi cặp một dòng; rỗng nếu không có."""
    names = _names(recent)
    latest: dict[tuple[str, str], int] = {}
    for _, speaker, target, t in _links(recent, now, self_id):
        pair = tuple(sorted((speaker, target)))
        latest[pair] = max(latest.get(pair, 0), t)
    lines = [f"- {names.get(a, a)} <-> {names.get(b, b)} (tin cuối cách đây {max(0, now - t) // 60_000} phút)"
             for (a, b), t in sorted(latest.items(), key=lambda kv: kv[1])]
    return "\n".join(lines)
