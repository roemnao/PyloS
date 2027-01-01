"""Các kho dữ liệu của bot (tên file: xem bot/userdata_paths.py), nằm trong gate/guest_house/data và management/owner/runtime.

Bot và giao diện quản lý (tiến trình riêng) cùng đọc/ghi các file này. Kho nào
cả hai bên cùng ghi thì luôn đọc lại file ngay trước khi sửa (đọc-sửa-ghi),
thay vì tin vào bản đang giữ trong RAM.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from collections import deque
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable

from pylos.lobby.dispatch.shared.userdata_paths import ACTIVE_MODEL_FILE, LOST_MEMORY_DIR, MEMORYDATA_FILE, SESSION_HISTORY_FILE, done_file, memorydata_day, memorydata_name
from pylos.lobby.dispatch.shared.text_files import JsonLinesFile, JsonObjectFile
from pylos.gate.fence.speech_limit.text_fold import fold
from pylos.lobby.dispatch.clock.vietnam_time import VN_TZ, now_ms, now_vn, today_vn

MODE_ALL = "all"
MODE_DEFAULT = "default"
MODES = (MODE_ALL, MODE_DEFAULT)
# /model flexible: bot lọc được đổi model cho cuộc trò chuyện (mặc định); /model fixed: giữ nguyên model đang dùng
MODEL_FLEXIBLE = "flexible"
MODEL_FIXED = "fixed"
MODEL_MODES = (MODEL_FLEXIBLE, MODEL_FIXED)


@dataclass
class GroupState:
    chat_id: str
    allowed: bool = False
    mode: str = MODE_DEFAULT
    label: str = ""
    blocked: bool = False  # bị /deny rõ ràng: vẫn bị chặn cả khi ALLOW_ALL_CHATS=true
    leaders: list[str] = field(default_factory=list)  # Zalo ID được nhờ bot giao lịch trong nhóm (/leader)
    leaders_all: bool = False  # /leader all: ai trong nhóm cũng giao lịch được
    leader_added_by: dict[str, str] = field(default_factory=dict)  # {leader: người đã thêm}
    teams: dict[str, dict[str, Any]] = field(default_factory=dict)  # {tên đội đã fold: {"name": tên hiển thị, "members": [uid]}}
    model_mode: str = MODEL_FLEXIBLE  # flexible | fixed (lệnh /model)


def _clean_map(value: Any) -> dict[str, str]:
    return {str(k): str(v) for k, v in value.items()} if isinstance(value, dict) else {}


def _clean_teams(value: Any) -> dict[str, dict[str, Any]]:
    teams: dict[str, dict[str, Any]] = {}
    if isinstance(value, dict):
        for key, team in value.items():
            if isinstance(team, dict) and isinstance(team.get("members"), list):
                teams[str(key)] = {"name": str(team.get("name") or key), "members": [str(m) for m in team["members"] if m]}
    return teams


def _mtime(path: Path) -> float | None:
    try:
        return os.stat(path).st_mtime_ns
    except FileNotFoundError:
        return None


class GroupStore:
    """group_settings.txt: mỗi dòng một nhóm {chat_id, allowed, mode, label, updated_at}.

    Tự nạp lại khi file bị sửa từ bên ngoài (giao diện quản lý), và đọc lại
    trước mỗi lần ghi để không ghi đè thay đổi của tiến trình kia.
    """

    def __init__(self, path: Path, seed_allowed: tuple[str, ...] = ()) -> None:
        self._file = JsonLinesFile(path)
        self._groups: dict[str, GroupState] = {}
        self._loaded_mtime: float | None = None
        self._load()
        self.allow_seed(seed_allowed)

    def allow_seed(self, chat_ids: tuple[str, ...]) -> None:
        """Cho phép các chat trong ALLOWED_CHAT_IDS (lúc khởi động, hoặc khi danh sách đổi trên web)."""
        if any(not self.get(chat_id).allowed for chat_id in chat_ids):
            self._update(chat_ids, lambda s: setattr(s, "allowed", True))

    def _load(self) -> None:
        groups: dict[str, GroupState] = {}
        for record in self._file.read_all():
            chat_id = str(record.get("chat_id", ""))
            if not chat_id:
                continue
            mode = record.get("mode") if record.get("mode") in MODES else MODE_DEFAULT
            leaders = record.get("leaders")
            groups[chat_id] = GroupState(
                chat_id, bool(record.get("allowed")), mode, str(record.get("label") or ""), bool(record.get("blocked")),
                [str(x) for x in leaders if x] if isinstance(leaders, list) else [], bool(record.get("leaders_all")),
                _clean_map(record.get("leader_added_by")), _clean_teams(record.get("teams")),
                record.get("model_mode") if record.get("model_mode") in MODEL_MODES else MODEL_FLEXIBLE,
            )
        self._groups = groups
        self._loaded_mtime = _mtime(self._file.path)

    def _refresh(self) -> None:
        if _mtime(self._file.path) != self._loaded_mtime:
            self._load()

    def get(self, chat_id: str) -> GroupState:
        self._refresh()
        return self._groups.get(chat_id) or GroupState(chat_id)

    def all(self) -> list[GroupState]:
        self._refresh()
        return list(self._groups.values())

    def _update(self, chat_ids: tuple[str, ...] | list[str], change) -> None:
        self._load()  # luôn đọc bản mới nhất trước khi sửa
        for chat_id in chat_ids:
            change(self._groups.setdefault(chat_id, GroupState(chat_id)))
        stamp = now_ms()
        self._file.rewrite([
            {"chat_id": g.chat_id, "allowed": g.allowed, "mode": g.mode, "label": g.label, "blocked": g.blocked,
             "leaders": g.leaders, "leaders_all": g.leaders_all,
             "leader_added_by": g.leader_added_by, "teams": g.teams, "model_mode": g.model_mode, "updated_at": stamp}
            for g in self._groups.values()
        ])
        self._loaded_mtime = _mtime(self._file.path)

    def set_allowed(self, chat_id: str, allowed: bool) -> GroupState:
        def change(state: GroupState) -> None:
            state.allowed = allowed
            state.blocked = not allowed  # /deny = chặn hẳn; /allow = bỏ chặn

        self._update([chat_id], change)
        return self._groups[chat_id]

    def is_allowed(self, chat_id: str, allow_all: bool) -> bool:
        """Được phép khi nằm trong danh sách cho phép, hoặc (ALLOW_ALL_CHATS) khi chưa bị chặn."""
        state = self.get(chat_id)
        return state.allowed or (allow_all and not state.blocked)

    def set_mode(self, chat_id: str, mode: str) -> GroupState:
        if mode not in MODES:
            raise ValueError(mode)
        self._update([chat_id], lambda s: setattr(s, "mode", mode))
        return self._groups[chat_id]

    def set_model_mode(self, chat_id: str, model_mode: str) -> GroupState:
        if model_mode not in MODEL_MODES:
            raise ValueError(model_mode)
        self._update([chat_id], lambda s: setattr(s, "model_mode", model_mode))
        return self._groups[chat_id]

    def set_label(self, chat_id: str, label: str) -> GroupState:
        self._update([chat_id], lambda s: setattr(s, "label", label.strip()[:60]))
        return self._groups[chat_id]

    def set_leaders(self, chat_id: str, *, add: tuple[str, ...] | list[str] = (),
                    remove: tuple[str, ...] | list[str] = (), all_: bool | None = None,
                    clear: bool = False, by: str = "") -> GroupState:
        """Danh sách người được nhờ bot giao lịch trong nhóm (lệnh /add leader, /remove leader, /leader)."""
        def change(state: GroupState) -> None:
            if clear:
                state.leaders, state.leaders_all, state.leader_added_by = [], False, {}
            if all_ is not None:
                state.leaders_all = all_
            leaders = [uid for uid in state.leaders if uid not in remove]
            added = [uid for uid in dict.fromkeys(add) if uid and uid not in leaders]
            leaders += added
            state.leaders = leaders
            state.leader_added_by = {u: b for u, b in state.leader_added_by.items() if u in leaders}
            for uid in added:
                if by:
                    state.leader_added_by[uid] = by

        self._update([chat_id], change)
        return self._groups[chat_id]

    def set_team(self, chat_id: str, name: str, *, add: tuple[str, ...] | list[str] = (),
                 remove: tuple[str, ...] | list[str] = ()) -> GroupState:
        """Tạo đội hoặc thêm / bớt người (lệnh /team). Tên đội không phân biệt hoa thường và dấu."""
        key = fold(name).strip()
        if not key:
            raise ValueError(name)

        def change(state: GroupState) -> None:
            team = state.teams.setdefault(key, {"name": name.strip()[:40], "members": []})
            members = [uid for uid in team["members"] if uid not in remove]
            members += [uid for uid in dict.fromkeys(add) if uid and uid not in members]
            team["members"] = members

        self._update([chat_id], change)
        return self._groups[chat_id]

    def delete_team(self, chat_id: str, name: str) -> bool:
        key = fold(name).strip()
        existed = key in self.get(chat_id).teams
        if existed:
            self._update([chat_id], lambda s: s.teams.pop(key, None))
        return existed

    def team_members(self, chat_id: str, name: str) -> list[str] | None:
        """Thành viên đội, hoặc None nếu không có đội tên đó."""
        team = self.get(chat_id).teams.get(fold(name).strip())
        return list(team["members"]) if team else None

    def can_assign(self, chat_id: str, user_id: str) -> bool:
        state = self.get(chat_id)
        return state.leaders_all or user_id in state.leaders


class SeenStore:
    """processed_message_ids.txt (management/owner/runtime): khóa các tin đã xử lý, chỉ giữ `keep` khóa gần nhất."""

    def __init__(self, path: Path, keep: int = 2000) -> None:
        self._file = JsonLinesFile(path)
        self._keep = keep
        records = self._file.tail(keep)
        self._order: deque[str] = deque((str(r.get("id")) for r in records if r.get("id")), maxlen=keep)
        self._set = set(self._order)
        self._appended = 0

    def __contains__(self, key: str) -> bool:
        return key in self._set

    def add(self, key: str) -> None:
        if key in self._set:
            return
        if len(self._order) == self._keep:
            self._set.discard(self._order[0])
        self._order.append(key)
        self._set.add(key)
        self._file.append({"id": key, "t": now_ms()})
        self._appended += 1
        if self._appended >= self._keep:
            self._file.rewrite([{"id": k} for k in self._order])
            self._appended = 0


_SAFE_NAME = re.compile(r"[^A-Za-z0-9_-]")


def safe_name(chat_id: str) -> str:
    """Tên file an toàn từ chat_id (chặn ../ và ký tự lạ)."""
    return _SAFE_NAME.sub("_", chat_id)[:120] or "_"


def hut_file(huts_dir: Path, chat_id: str, name: str) -> Path:
    """Túp lều của một người / nhóm: huts/<chat_id>/<name>. Mỗi người, mỗi nhóm một thư mục riêng."""
    return huts_dir / safe_name(chat_id) / name


class HistoryStore:
    """huts/<chat_id>/session_history.txt: mỗi lượt một dòng {role, uid, name, text, t}."""

    def __init__(self, huts_dir: Path, keep: int = 200) -> None:
        self._dir = huts_dir
        self.keep = keep

    def _file(self, chat_id: str) -> JsonLinesFile:
        return JsonLinesFile(hut_file(self._dir, chat_id, SESSION_HISTORY_FILE))

    def append(self, chat_id: str, role: str, text: str, uid: str = "", name: str = "",
               media: list[str] | None = None) -> None:
        """`media`: msg_id của tệp ảnh/video/tin thoại đính kèm lượt này (xem gate/main_gate/media)."""
        f = self._file(chat_id)
        record: dict[str, Any] = {"role": role, "uid": uid, "name": name, "text": text, "t": now_ms()}
        if media:
            record["media"] = media
        f.append(record)
        if f.count_lines() > self.keep * 2:
            f.trim(self.keep)

    def recent(self, chat_id: str, n: int) -> list[dict[str, Any]]:
        return self._file(chat_id).tail(n)

    def clear(self, chat_id: str) -> None:
        self._file(chat_id).rewrite([])


SUMMARY_ROLE = "summary"  # dòng đầu file memorydata hôm nay: tóm tắt các ngày trước
SUMMARY_INPUT_CHARS = 100_000  # tóm tắt chỉ đọc từng này ký tự tin mới nhất (file 1 MB gửi hết thì hết hạn mức token ngày)


def clip_words(text: str, max_words: int) -> str:
    """Cắt còn tối đa `max_words` từ (model đôi khi viết dài hơn lời dặn)."""
    words = text.split()
    if max_words <= 0 or len(words) <= max_words:
        return text.strip()
    return " ".join(words[:max_words]) + "…"


def people_in(records: list[dict[str, Any]], self_id: str = "") -> dict[str, str]:
    """{uid: tên} những người có tin trong `records`; kèm chính bot (`self_id`) dưới tên "trợ lý"."""
    names = {str(r["uid"]): str(r.get("name") or r["uid"]) for r in records if r.get("role") == "user" and r.get("uid")}
    if self_id:
        names[self_id] = "trợ lý"
    return names


def aimed_at(record: dict[str, Any], names: dict[str, str]) -> str:
    """Tin này nói với ai, để viết "A → B"; rỗng nếu không rõ. Tên kèm "?" là bộ lọc AI đoán, không phải tag/quote/gọi tên."""
    targets = [names.get(str(u), "người khác") for u in record.get("to") or []]
    if targets:
        return ", ".join(dict.fromkeys(targets))
    if record.get("role") == "model":
        return ""
    decision = record.get("filter") or {}
    if decision.get("passed"):
        return "trợ lý?" if decision.get("stage") == "ai" else "trợ lý"
    return f"{decision['to']}?" if decision.get("to") else ""


def memory_line(record: dict[str, Any], bot: str = "Trợ lý", limit: int = 500, names: dict[str, str] | None = None) -> str:
    """Một tin memorydata thành dòng "[dd/mm HH:MM] Tên: nội dung" (cho tool read_chat_history và bản tóm tắt).

    Có `names` ({uid: tên}) thì ghi cả người nghe: "Tên → Người nghe: nội dung"."""
    when = datetime.fromtimestamp(int(record.get("t") or 0) / 1000, VN_TZ).strftime("%d/%m %H:%M")
    who = bot if record.get("role") == "model" else str(record.get("name") or "?")
    target = aimed_at(record, names) if names is not None else ""
    if target:
        who = f"{who} → {target}"
    kind = record.get("type", "text")
    if kind == "text":
        text = str(record.get("text") or "")
    else:
        label = {"photo": "ảnh", "video": "video", "voice": "ghi âm"}.get(kind, "ảnh/sticker/tệp")
        text = f"[{label}] {record.get('text') or ''}".strip()
    return f"[{when}] {who}: {text[:limit]}"


@dataclass
class ArchivePlan:
    """Việc cất memorydata ngày cũ của một túp lều (MemoryDataStore.archive_plan)."""
    files: list[Path]  # mọi file ngày cũ còn trong túp lều, cũ trước: sẽ chuyển vào lost_memory
    previous: str  # tóm tắt gần nhất đang có (dòng đầu của file mới nhất có tóm tắt)
    text: str  # tin của các file chưa được tóm tắt; rỗng = không cần gọi AI
    names: dict[Path, str] = field(default_factory=dict)  # tên file trong lost_memory

    def prompt(self) -> str:
        previous = f"Tóm tắt trước đó:\n{self.previous}\n\n" if self.previous else ""
        return f"{previous}Tin nhắn:\n{self.text}"


class MemoryDataStore:
    """huts/<chat_id>/memorydata_<dd-mm-yyyy>.txt: MỌI tin trong ngày của hội thoại (kể cả tin bộ lọc chặn), mỗi dòng một JSON.

    {"t", "role": "user"|"model", "msg_id", "uid", "name", "type": "text"|"other", "text",
     "filter": {"passed", "stage", "reason"}}   (câu trả lời của bot không có "filter")
    Dòng đầu có thể là tóm tắt các ngày trước: {"t", "role": "summary", "text", "from": [tên file đã tóm tắt]}.

    Sang ngày mới, bot tóm tắt file ngày cũ vào đầu file hôm nay rồi chuyển file cũ vào huts/<chat_id>/lost_memory/
    (archive_plan + archive). File ngày cũ chưa chuyển được (AI lỗi) vẫn được đọc như thường. memorydata.txt kiểu cũ
    (trước khi chia theo ngày) được coi là file ngày cũ.

    Khác HistoryStore (session gửi cho Gemini, chỉ có tin qua lọc). Bot đọc file này qua tool read_chat_history.
    """

    def __init__(self, huts_dir: Path, keep: int = 5000, today: Callable[[], date] | None = None) -> None:
        self._dir = huts_dir
        self.keep = keep
        self._today = today or (lambda: now_vn().date())

    def hut(self, chat_id: str) -> Path:
        return self._dir / safe_name(chat_id)

    def path(self, chat_id: str) -> Path:
        """File memorydata của hôm nay (giờ Việt Nam)."""
        return self.hut(chat_id) / memorydata_name(self._today())

    def lost_dir(self, chat_id: str) -> Path:
        return self.hut(chat_id) / LOST_MEMORY_DIR

    def old_files(self, chat_id: str) -> list[Path]:
        """File memorydata không phải của hôm nay còn trong túp lều (kể cả memorydata.txt kiểu cũ), cũ trước."""
        hut = self.hut(chat_id)
        today = self.path(chat_id).name
        try:
            entries = list(hut.iterdir())
        except (FileNotFoundError, NotADirectoryError):
            return []
        found = [(date.min, p) if p.name == MEMORYDATA_FILE else (memorydata_day(p.name), p)
                 for p in entries if p.name != today and p.is_file()]
        return [p for day, p in sorted((d, p) for d, p in found if d is not None)]

    def _files_newest_first(self, chat_id: str) -> list[Path]:
        return [self.path(chat_id), *reversed(self.old_files(chat_id))]

    def _append(self, chat_id: str, record: dict[str, Any]) -> None:
        f = JsonLinesFile(self.path(chat_id))
        f.append(record)
        if self.keep and f.count_lines() > self.keep * 2:
            records = f.read_all()
            head = records[:1] if records and records[0].get("role") == SUMMARY_ROLE else []
            f.rewrite(head + records[len(head):][-self.keep:])  # cắt bớt tin nhưng giữ tóm tắt ở đầu

    def add_user(self, chat_id: str, *, msg_id: str | None, uid: str, name: str, text: str | None,
                 is_text: bool, decision: dict[str, Any], kind: str = "", to: list[str] | None = None) -> None:
        """`kind`: photo | video | voice ... cho tin không phải chữ (rỗng: "other").
        `to`: uid những người tin này nhắm tới (@tag, quote, gọi tên); dùng để biết ai đang nói chuyện với ai."""
        record = {
            "t": now_ms(), "role": "user", "msg_id": msg_id, "uid": uid, "name": name,
            "type": "text" if is_text else (kind if kind and kind != "text" else "other"),
            "text": text or "", "filter": decision,
        }
        if to:
            record["to"] = to
        self._append(chat_id, record)

    def add_model(self, chat_id: str, text: str, to: str = "") -> None:
        """`to`: uid người mà câu này trả lời."""
        record: dict[str, Any] = {"t": now_ms(), "role": "model", "text": text}
        if to:
            record["to"] = [to]
        self._append(chat_id, record)

    def recent(self, chat_id: str, n: int) -> list[dict[str, Any]]:
        """`n` tin gần nhất (không gồm dòng tóm tắt): file hôm nay, thiếu thì đọc thêm file ngày cũ chưa cất."""
        if n <= 0:
            return []
        records: list[dict[str, Any]] = []
        for path in self._files_newest_first(chat_id):
            records = [r for r in JsonLinesFile(path).read_all() if r.get("role") != SUMMARY_ROLE] + records
            if len(records) >= n:
                break
        return records[-n:]

    def history_for_review(self, chat_id: str, n: int) -> list[dict[str, Any]]:
        """Như `recent` nhưng đọc cả lost_memory/ (các ngày đã cất): dùng cho /evaluate."""
        records = self.recent(chat_id, n)
        lost = self.lost_dir(chat_id)
        if len(records) >= n or not lost.is_dir():
            return records
        dated = sorted((day, p) for p in lost.iterdir() if (day := memorydata_day(p.name)) is not None)
        for _, path in reversed(dated):
            records = [r for r in JsonLinesFile(path).read_all() if r.get("role") != SUMMARY_ROLE] + records
            if len(records) >= n:
                break
        return records[-n:]

    def since(self, chat_id: str, after_ms: int) -> list[dict[str, Any]]:
        """Mọi tin mới hơn `after_ms`, kể cả trong lost_memory/ (không gồm dòng tóm tắt)."""
        lost = self.lost_dir(chat_id)
        dated = sorted((day, p) for p in lost.iterdir() if (day := memorydata_day(p.name)) is not None) \
            if lost.is_dir() else []
        found: list[dict[str, Any]] = []
        for path in [*self._files_newest_first(chat_id), *(p for _, p in reversed(dated))]:
            records = [r for r in JsonLinesFile(path).read_all() if r.get("role") != SUMMARY_ROLE]
            found = [r for r in records if int(r.get("t") or 0) > after_ms] + found
            if records and int(records[0].get("t") or 0) <= after_ms:
                break  # các file cũ hơn đều đã đọc
        return found

    @staticmethod
    def _head(path: Path) -> dict[str, Any] | None:
        """Dòng tóm tắt ở đầu file, nếu có."""
        try:
            with open(path, encoding="utf-8") as fh:
                first = fh.readline().strip()
        except (FileNotFoundError, NotADirectoryError):
            return None
        try:
            record = json.loads(first) if first else None
        except json.JSONDecodeError:
            return None
        return record if isinstance(record, dict) and record.get("role") == SUMMARY_ROLE else None

    def summary(self, chat_id: str) -> str:
        """Tóm tắt các ngày trước đang có (rỗng nếu chưa có)."""
        for path in self._files_newest_first(chat_id):
            head = self._head(path)
            if head:
                return str(head.get("text") or "")
        return ""

    def _lost_name(self, path: Path) -> str:
        """Tên trong lost_memory: giữ tên file ngày; memorydata.txt kiểu cũ lấy ngày của tin cuối."""
        if path.name != MEMORYDATA_FILE:
            return path.name
        records = JsonLinesFile(path).read_all()
        stamp = int(records[-1].get("t") or 0) / 1000 if records else 0
        when = datetime.fromtimestamp(stamp or path.stat().st_mtime, VN_TZ)
        return memorydata_name(when.date())

    def archive_plan(self, chat_id: str, max_chars: int = SUMMARY_INPUT_CHARS) -> ArchivePlan | None:
        """Có file ngày cũ trong túp lều thì trả việc cần làm; None nếu không có gì để cất.

        File đã nằm trong "from" của một dòng tóm tắt (bot tắt giữa lúc cất) thì chỉ chuyển đi, không tóm tắt lại."""
        files = self.old_files(chat_id)
        if not files:
            return None
        previous, covered = "", set()
        for path in self._files_newest_first(chat_id):
            head = self._head(path)
            if head:
                covered.update(str(n) for n in head.get("from") or [])
                previous = previous or str(head.get("text") or "")
        lines = [memory_line(r) for path in files if path.name not in covered
                 for r in JsonLinesFile(path).read_all() if r.get("role") != SUMMARY_ROLE]
        text = "\n".join(lines)
        if len(text) > max_chars:
            text = text[-max_chars:].partition("\n")[2]  # bỏ dòng bị cắt dở ở đầu
        return ArchivePlan(files, previous, text, {p: self._lost_name(p) for p in files})

    def archive(self, chat_id: str, plan: ArchivePlan, summary: str | None) -> list[Path]:
        """Ghi `summary` lên đầu file hôm nay (None/rỗng: không ghi), rồi chuyển các file ngày cũ vào lost_memory.

        Ghi tóm tắt trước, chuyển file sau: tắt giữa chừng thì lần sau chỉ chuyển nốt (xem archive_plan).
        Không có await ở giữa nên tin mới của cùng hội thoại không chen vào lúc đọc-sửa-ghi."""
        today = JsonLinesFile(self.path(chat_id))
        if summary:
            records = [r for r in today.read_all() if r.get("role") != SUMMARY_ROLE]
            head = {"t": now_ms(), "role": SUMMARY_ROLE, "text": summary, "from": [p.name for p in plan.files]}
            today.rewrite([head, *records])
        elif not today.path.exists():
            today.rewrite([])  # không có gì để tóm tắt: tạo file hôm nay luôn
        lost = self.lost_dir(chat_id)
        lost.mkdir(parents=True, exist_ok=True)
        moved = []
        for path in plan.files:
            if not path.exists():
                continue
            name = plan.names.get(path) or path.name
            target, number = lost / name, 1
            while target.exists():  # trùng tên (ví dụ memorydata.txt kiểu cũ cùng ngày): thêm _2, _3...
                number += 1
                target = lost / f"{Path(name).stem}_{number}{Path(name).suffix}"
            shutil.move(str(path), str(target))
            moved.append(target)
        return moved


class ActiveModelStore:
    """huts/<chat_id>/active_model.txt: hồ sơ + model + thinking bot lọc đang giữ cho cuộc trò chuyện này.

    {"profile", "model", "thinking", "fallbacks": [...], "since"}. Giữ cho tới khi bot lọc đổi lần sau.
    Đọc lại file mỗi lần (bot và trang quản lý là hai tiến trình)."""

    def __init__(self, huts_dir: Path) -> None:
        self._dir = huts_dir

    def _file(self, chat_id: str) -> JsonObjectFile:
        return JsonObjectFile(hut_file(self._dir, chat_id, ACTIVE_MODEL_FILE))

    def get(self, chat_id: str) -> dict[str, Any]:
        data = self._file(chat_id).read()
        if not data.get("model"):
            return {}
        fallbacks = data.get("fallbacks")
        return {"profile": str(data.get("profile") or ""), "model": str(data["model"]),
                "thinking": str(data.get("thinking") or ""),
                "fallbacks": [str(f) for f in fallbacks if f] if isinstance(fallbacks, list) else [],
                "since": data.get("since")}

    def set(self, chat_id: str, *, profile: str, model: str, thinking: str, fallbacks: tuple[str, ...] = ()) -> None:
        self._file(chat_id).write({"profile": profile, "model": model, "thinking": thinking,
                                   "fallbacks": list(fallbacks), "since": now_ms()})


class StateStore:
    """bot_status.txt (management/owner/runtime): thời điểm khởi động, lần poll cuối, tin cuối (để healthcheck)."""

    def __init__(self, path: Path) -> None:
        self._file = JsonObjectFile(path)
        self.data = self._file.read()

    def update(self, **fields: Any) -> None:
        self.data.update(fields)
        self._file.write(self.data)


class UsageStore:
    """token_usage.txt: số token Gemini đã dùng trong ngày (giờ Việt Nam).

    Không giữ số trong RAM: mỗi lần đọc/ghi đều đọc file, để bot và trang
    "Chat thử" của giao diện cùng cộng token mà không mất số của nhau.
    """

    def __init__(self, path: Path) -> None:
        self._file = JsonObjectFile(path)

    def _read(self) -> dict[str, Any]:
        data = self._file.read()
        if data.get("day") != today_vn():
            return {"day": today_vn(), "tokens": 0, "notified": []}
        return {"day": data["day"], "tokens": int(data.get("tokens") or 0), "notified": list(data.get("notified") or [])}

    def add(self, tokens: int) -> int:
        data = self._read()
        data["tokens"] += max(0, tokens)
        self._file.write(data)
        return data["tokens"]

    def used_today(self) -> int:
        return self._read()["tokens"]

    def mark_notified(self, chat_id: str) -> bool:
        """Trả về True nếu đây là lần đầu báo cho chat này trong ngày."""
        data = self._read()
        if chat_id in data["notified"]:
            return False
        data["notified"].append(chat_id)
        self._file.write(data)
        return True


class DailyCounter:
    """web_search_usage.txt: bộ đếm theo ngày Việt Nam (lượt web_search trong ngày, có giới hạn WEB_SEARCH_PER_DAY).

    Đọc/ghi file mỗi lần, như UsageStore, để bot và trang "Chat thử" cùng đếm."""

    def __init__(self, path: Path) -> None:
        self._file = JsonObjectFile(path)

    def today(self) -> int:
        data = self._file.read()
        return int(data.get("count") or 0) if data.get("day") == today_vn() else 0

    def incr(self, amount: int = 1) -> int:
        count = self.today() + max(0, amount)
        self._file.write({"day": today_vn(), "count": count})
        return count


class StatsStore:
    """daily_stats.txt: số liệu theo ngày {"2026-10-22": {"received", "replied", "errors", "tokens", ...}}."""

    # filter_pass / filter_block: số tin trong nhóm bộ lọc cho qua / chặn
    FIELDS = ("received", "replied", "errors", "tokens", "filter_pass", "filter_block", "images")

    def __init__(self, path: Path, keep_days: int = 90) -> None:
        self._file = JsonObjectFile(path)
        self._keep_days = keep_days

    def incr(self, field: str, amount: int = 1) -> None:
        if field not in self.FIELDS or amount <= 0:
            return
        data = self._file.read()
        day = data.setdefault(today_vn(), {})
        day[field] = int(day.get(field) or 0) + amount
        for old in sorted(data)[:-self._keep_days]:
            del data[old]
        self._file.write(data)

    def days(self, n: int = 14) -> list[dict[str, Any]]:
        data = self._file.read()
        return [
            {"day": day, **{f: int((data.get(day) or {}).get(f) or 0) for f in self.FIELDS}}
            for day in sorted(data)[-n:]
        ]

    def today(self) -> dict[str, int]:
        day = self._file.read().get(today_vn()) or {}
        return {f: int(day.get(f) or 0) for f in self.FIELDS}


class ActivityStore:
    """chat_activity.txt: lần nhắn cuối của mỗi chat {chat_id: {type, last_seen, last_name}}.

    Zalo không gửi tên nhóm, nên giao diện dùng thông tin này (cùng nhãn tự đặt)
    để bạn nhận ra nhóm nào là nhóm nào, kể cả nhóm chưa được cho phép.
    """

    def __init__(self, path: Path) -> None:
        self._file = JsonObjectFile(path)

    def touch(self, chat_id: str, chat_type: str, name: str) -> None:
        data = self._file.read()
        data[chat_id] = {"type": chat_type, "last_seen": now_ms(), "last_name": name}
        self._file.write(data)

    def all(self) -> dict[str, dict[str, Any]]:
        return self._file.read()


class FailedStore:
    """failed_replies.txt: tin không gửi được sau khi đã thử lại (dead-letter).

    Chỉ nối thêm (bot ghi). Tin đã gửi lại/bỏ qua được ghi id vào failed_replies_done.txt
    (giao diện ghi), nên hai tiến trình không bao giờ ghi đè file của nhau.
    """

    def __init__(self, path: Path) -> None:
        self._file = JsonLinesFile(path)
        self._done = JsonLinesFile(path.with_name(done_file(path.name)))

    def add(self, chat_id: str, text: str, error: str) -> None:
        stamp = now_ms()
        self._file.append({"id": f"{stamp}-{os.urandom(3).hex()}", "chat_id": chat_id, "text": text, "error": error, "t": stamp})

    def pending(self) -> list[dict[str, Any]]:
        done = {str(r.get("id")) for r in self._done.read_all()}
        records = []
        for index, record in enumerate(self._file.read_all()):
            record.setdefault("id", f"legacy-{index}-{record.get('t', 0)}")
            if record["id"] not in done:
                records.append(record)
        return records

    def mark_done(self, failed_id: str, how: str) -> None:
        self._done.append({"id": failed_id, "how": how, "t": now_ms()})
