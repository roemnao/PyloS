"""Lệnh trong chat theo vai trò (xem core/roles.py): basic, leader, owner (OWNER_ZALO_ID)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Callable

from pylos.lobby.office.agent_tools.assign_events import match_member
from pylos.lobby.dispatch.permissions.roles import BASIC, LABEL, LEADER, LEADER_OFF, LEADER_REMOVE, OWNER, allows, required_role
from pylos.gate.fence.speech_limit.text_fold import fold
from pylos.lobby.dispatch.shared.storage import (
    MODE_ALL, MODE_DEFAULT, MODEL_FIXED, MODEL_FLEXIBLE, ActiveModelStore, GroupStore, HistoryStore, UsageStore,
)
from pylos.gate.main_gate.zalo import IncomingMessage

COMMANDS = ("help", "mode", "model", "allow", "deny", "status", "reset", "id", "leader", "add", "remove", "team", "vaitro", "role", "evaluate", "adapt")

HELP_LINES: tuple[tuple[str, str, str], ...] = (
    (BASIC, "/help", "danh sách lệnh bạn dùng được"),
    (BASIC, "/id", "xem chat id và user id"),
    (BASIC, "/role", "xem vai trò của bạn trong nhóm này"),
    (BASIC, "/leader", "xem ai là leader của nhóm này"),
    (BASIC, "/team", "xem các đội của nhóm; /team name: xem thành viên đội"),
    (LEADER, "/add leader @a @b", "cho a, b làm leader (giao việc được) trong nhóm này"),
    (LEADER, "/team name @a @b", "tạo đội hoặc thêm người vào đội"),
    (LEADER, "/team name remove @a", "bỏ người khỏi đội"),
    (LEADER, "/team delete name", "xoá đội"),
    (OWNER, "/remove leader @a", "gỡ leader"),
    (OWNER, "/leader all | /leader off", "cả nhóm là leader | xoá hết leader"),
    (OWNER, "/mode all | /mode default", "bộ lọc AI | chỉ trả lời khi được gọi (/bot, @tag, tên bot)"),
    (OWNER, "/model flexible | /model fixed", "bot lọc được đổi model theo loại việc | giữ nguyên model đang dùng"),
    (OWNER, "/allow, /deny", "cho phép hoặc chặn nhóm này dùng bot"),
    (OWNER, "/status", "xem trạng thái"),
    (OWNER, "/reset", "xóa lịch sử hội thoại của nhóm này"),
    (OWNER, "/evaluate main | filter", "bot tự xem lại các tin gần đây, ghi lỗi vào experience.md"),
    (OWNER, '/evaluate main explain "lỗi"', "tự chỉ ra lỗi để bot ghi lại (filter cũng vậy)"),
    (OWNER, "/adapt high | medium | low | none", "tự đánh giá ngầm mỗi 3 giờ / 12 giờ / 24 giờ / tắt"),
)
NEED_ROLE = "Lệnh này cần quyền {needed} (bạn đang là {role})."


def help_text(role: str) -> str:
    lines = [f"- {cmd}: {desc}" for need, cmd, desc in HELP_LINES if allows(role, need)]
    return f"Lệnh bạn dùng được (vai trò: {LABEL[role]}):\n" + "\n".join(lines)


@dataclass(frozen=True)
class ParsedCommand:
    name: str
    arg: str  # đã hạ chữ thường
    raw: str = ""  # nguyên văn (lời giải thích của /evaluate ... explain)


def parse_command(text: str | None) -> ParsedCommand | None:
    if not text:
        return None
    stripped = text.strip()
    if not stripped.startswith("/"):
        return None
    head, _, rest = stripped[1:].partition(" ")
    name = head.split("@", 1)[0].lower()
    if name not in COMMANDS:
        return None
    return ParsedCommand(name, rest.strip().lower(), rest.strip())


def parse_reply_command(text: str | None) -> ParsedCommand | None:
    """Như parse_command, nhưng chịu được "@Tên ai đó" ở đầu: trả lời tin của người khác thì Zalo tự chèn @tag người đó."""
    cmd = parse_command(text)
    if cmd is not None or not text or not text.strip().startswith("@"):
        return cmd
    match = re.match(r"@(.+?)\s+(/\S.*)", text.strip(), re.DOTALL)
    if match is None:
        return None
    # Tên Zalo viết hoa từng chữ: "@Hồ Vĩnh Trung /lệnh" mới là tag, "@Trung nhờ /mode" thì không.
    words = match.group(1).split()
    if len(words) > 6 or not all(w[0].isupper() or w[0].isdigit() for w in words):
        return None
    return parse_command(match.group(2))


def describe_mode(mode: str, triggers: tuple[str, ...]) -> str:
    if mode == MODE_ALL:
        return "all (bộ lọc AI: trả lời khi được gọi hoặc khi AI thấy tin đang nhờ bot)"
    return f"default (chỉ trả lời khi được gọi: {', '.join(triggers)}, @tag hoặc tên bot)"


def describe_model(model_mode: str, active: dict) -> str:
    held = (f"{active['model']} (thinking {active['thinking'] or 'mặc định'}, việc {active['profile'] or '?'})"
            if active else "model chính, bot lọc chưa đổi lần nào")
    if model_mode == MODEL_FIXED:
        return f"fixed (bot lọc không đổi model). Đang dùng: {held}."
    return f"flexible (bot lọc được đổi model theo loại việc). Đang giữ: {held}."


class CommandHandler:
    def __init__(
        self,
        groups: GroupStore,
        history: HistoryStore,
        usage: UsageStore,
        triggers: tuple[str, ...],
        daily_budget: int,
        allow_all: bool = False,
        active_models: ActiveModelStore | None = None,
    ) -> None:
        self.groups = groups
        self.history = history
        self.usage = usage
        self.triggers = triggers
        self.daily_budget = daily_budget
        self.allow_all = allow_all
        self.active_models = active_models
        # Bot gắn vào: các dòng /status chỉ bot biết (model đang dùng, mức /adapt của chat).
        self.extra_status: Callable[[str], list[str]] | None = None

    def handle(self, cmd: ParsedCommand, msg: IncomingMessage, role: str = OWNER,
               members: dict[str, str] | None = None, self_id: str = "") -> str:
        """Trả lời cho lệnh; chuỗi rỗng = không đáp (lệnh không dành cho bot, ví dụ `/add` không kèm `leader`)."""
        chat_id = msg.chat_id
        members = members or {}
        if cmd.name in ("add", "remove") and not cmd.arg.startswith("leader"):
            return ""
        needed = required_role(cmd.name, cmd.arg)
        if not allows(role, needed):
            return NEED_ROLE.format(needed=LABEL[needed], role=LABEL[role])
        if cmd.name == "help":
            return help_text(role)
        if cmd.name in ("vaitro", "role"):
            return f"Vai trò của bạn trong cuộc trò chuyện này: {LABEL[role]}."
        if cmd.name == "id":
            return f"chat_id: {chat_id}\nuser_id của bạn: {msg.from_id}\nloại: {msg.chat_type}"
        if cmd.name == "allow":
            self.groups.set_allowed(chat_id, True)
            mode = self.groups.get(chat_id).mode
            return f"Đã cho phép cuộc trò chuyện này dùng bot. Chế độ: {describe_mode(mode, self.triggers)}."
        if cmd.name == "deny":
            self.groups.set_allowed(chat_id, False)
            return "Đã chặn cuộc trò chuyện này. Bot sẽ không trả lời ở đây nữa (kể cả khi bật cho phép mọi chat)."
        if cmd.name == "reset":
            self.history.clear(chat_id)
            return "Đã xóa lịch sử hội thoại của cuộc trò chuyện này."
        if cmd.name == "mode":
            if cmd.arg in (MODE_ALL, MODE_DEFAULT):
                self.groups.set_mode(chat_id, cmd.arg)
                return f"Đã chuyển sang chế độ {describe_mode(cmd.arg, self.triggers)}."
            if cmd.arg:
                return "Chế độ không hợp lệ. Dùng /mode all hoặc /mode default."
            return f"Chế độ hiện tại: {describe_mode(self.groups.get(chat_id).mode, self.triggers)}."
        if cmd.name == "model":
            if cmd.arg in (MODEL_FLEXIBLE, MODEL_FIXED):
                self.groups.set_model_mode(chat_id, cmd.arg)
            elif cmd.arg:
                return "Dùng /model flexible (bot lọc được đổi model) hoặc /model fixed (giữ nguyên model đang dùng)."
            active = self.active_models.get(chat_id) if self.active_models else {}
            prefix = "Đã chuyển sang chế độ model " if cmd.arg else "Chế độ model hiện tại: "
            return prefix + describe_model(self.groups.get(chat_id).model_mode, active)
        if cmd.name in ("leader", "add", "remove"):
            return self._leader(cmd, msg, members, self_id)
        if cmd.name == "team":
            return self._team(cmd.arg, msg, members, self_id)
        if cmd.name == "status":
            state = self.groups.get(chat_id)
            budget = f"/{self.daily_budget}" if self.daily_budget else " (không giới hạn)"
            return (
                f"Cho phép: {'có' if self.groups.is_allowed(chat_id, self.allow_all) else 'không'}"
                f"{' (mọi chat đều được phép, trừ chat bị /deny)' if self.allow_all else ''}\n"
                f"Chế độ: {describe_mode(state.mode, self.triggers)}\n"
                f"Chế độ model: {state.model_mode}\n"
                f"Token hôm nay: {self.usage.used_today()}{budget}"
            ) + "".join(f"\n{line}" for line in (self.extra_status(chat_id) if self.extra_status else []))
        return help_text(role)

    # ---------- leader ----------

    def _leader(self, cmd: ParsedCommand, msg: IncomingMessage, members: dict[str, str], self_id: str) -> str:
        if not msg.is_group:
            return "Dùng lệnh này trong nhóm: mỗi nhóm có danh sách leader riêng."
        chat_id = msg.chat_id
        arg = cmd.arg
        # /add leader @a và /remove leader @a: bỏ chữ "leader" để dùng chung với dạng cũ /leader @a, /leader bo @a.
        if cmd.name in ("add", "remove"):
            arg = arg.removeprefix("leader").strip()
            if cmd.name == "remove":
                arg = f"bo {arg}"
            if not arg or arg == "bo ":
                return f"Thiếu người: /{cmd.name} leader @tên."
        head, _, rest = arg.partition(" ")
        if head in LEADER_OFF:
            self.groups.set_leaders(chat_id, clear=True)
            return "Đã xoá danh sách leader. Trong nhóm này chỉ owner được nhờ bot giao lịch."
        if head == "all":
            self.groups.set_leaders(chat_id, all_=True)
            return "Đã cho phép mọi người trong nhóm này nhờ bot giao lịch."
        if not arg:
            return self._describe_leaders(chat_id, members)
        removing = head in LEADER_REMOVE
        people, missing = _pick_people(rest if removing else arg, msg.mentions, members, self_id)
        if not people:
            hint = f" Không tìm thấy: {', '.join(missing)}." if missing else ""
            return f"Chưa chọn được ai.{hint} Tag người đó: /add leader @tên (hoặc gõ Zalo ID)."
        names = ", ".join(members.get(uid) or uid for uid in people)
        if removing:
            self.groups.set_leaders(chat_id, remove=people)
            text = f"Đã gỡ quyền leader của: {names}."
        else:
            self.groups.set_leaders(chat_id, add=people, by=msg.from_id)
            text = f"Đã cho làm leader trong nhóm này: {names}."
        if missing:
            text += f" Không tìm thấy: {', '.join(missing)}."
        return text

    def _describe_leaders(self, chat_id: str, members: dict[str, str]) -> str:
        state = self.groups.get(chat_id)
        if state.leaders_all:
            return "Trong nhóm này ai cũng được nhờ bot giao lịch (owner dùng /leader off để tắt)."
        if not state.leaders:
            return "Nhóm này chưa có leader: chỉ owner được nhờ bot giao lịch. Thêm bằng /add leader @tên."
        names = ", ".join(members.get(uid) or uid for uid in state.leaders)
        return f"Leader của nhóm này: {names}."

    # ---------- đội ----------

    def _team(self, arg: str, msg: IncomingMessage, members: dict[str, str], self_id: str) -> str:
        if not msg.is_group:
            return "Dùng /team trong nhóm: mỗi nhóm có các đội riêng."
        chat_id = msg.chat_id
        state = self.groups.get(chat_id)
        if not arg:
            if not state.teams:
                return "Nhóm này chưa có đội. Leader tạo bằng /team name @a @b."
            return "Các đội: " + "; ".join(
                f"{t['name']} ({len(t['members'])})" for t in state.teams.values()) + "."
        name, _, rest = arg.partition(" ")
        rest = rest.strip()
        label = lambda uids: ", ".join(members.get(u) or u for u in uids) or "chưa có ai"  # noqa: E731
        if name in ("xoa", "xoá", "xóa", "delete"):
            if not rest:
                return "Thiếu tên đội: /team delete name."
            return f"Đã xoá đội {rest}." if self.groups.delete_team(chat_id, rest) else f"Không có đội {rest}."
        if not rest:
            found = self.groups.team_members(chat_id, name)
            if found is None:
                return f"Không có đội {name}. Xem danh sách bằng /team."
            return f"Đội {state.teams[fold(name).strip()]['name']}: {label(found)}."
        head, _, who = rest.partition(" ")
        removing = head in LEADER_REMOVE
        people, missing = _pick_people(who if removing else rest, msg.mentions, members, self_id)
        if not people:
            hint = f" Không tìm thấy: {', '.join(missing)}." if missing else ""
            return f"Chưa chọn được ai.{hint} Dùng /team {name} @a @b."
        if removing:
            if self.groups.team_members(chat_id, name) is None:
                return f"Không có đội {name}."
            team = self.groups.set_team(chat_id, name, remove=people)
            text = f"Đã bỏ khỏi đội {name}: {label(people)}."
        else:
            team = self.groups.set_team(chat_id, name, add=people)
            text = f"Đội {name} hiện có: {label(team.teams[fold(name).strip()]['members'])}."
        if missing:
            text += f" Không tìm thấy: {', '.join(missing)}."
        return text


def _pick_people(text: str, mentions: tuple[str, ...], members: dict[str, str],
                 self_id: str) -> tuple[list[str], list[str]]:
    """(Zalo ID được chọn, tên không tìm thấy). Ưu tiên @tag thật; không có thì khớp tên thành viên hoặc ID gõ thẳng."""
    tagged = [uid for uid in dict.fromkeys(mentions) if uid and uid != self_id]
    if tagged:
        return tagged, []
    names = [n.strip(" ,") for n in (text.split("@") if "@" in text else re.split(r"[,\s]+", text))]
    people: list[str] = []
    missing: list[str] = []
    for name in filter(None, names):
        found = match_member(name, members)
        if len(found) == 1:
            people.append(found[0])
        elif not found and name.isdigit() and len(name) >= 6:
            people.append(name)  # Zalo ID gõ thẳng
        else:
            missing.append(name if not found else f"{name} (trùng nhiều người)")
    return list(dict.fromkeys(people)), missing
