"""Sổ agent: PyloS có những agent nào, ai đang bật, ai dùng model và công cụ gì.

  agents.txt (Settings.data_dir)               danh sách agent; chưa có file thì dùng DEFAULT_AGENTS
  residents/<id>/workspace/SOUL.md             nhân cách của agent (agent chính: Settings.workspace_dir)

Bot và trang quản lý là hai tiến trình: trang quản lý ghi, bot chỉ đọc (đọc lại file mỗi lần hỏi nên đổi là có hiệu lực ngay).
Pylos là agent chính: nói chuyện trên Zalo, không xoá được; tắt ở đây chỉ là không tham gia nhóm agent.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from pylos.lobby.office.agent_tools import current_names
from pylos.lobby.dispatch.shared.config import THINKING_LEVELS, Settings
from pylos.lobby.dispatch.shared.text_files import JsonObjectFile, atomic_write_text
from pylos.lobby.dispatch.shared.userdata_paths import AGENTS_FILE

MAIN_ID = "pylos"
OWNER_ID = "owner"  # chủ hệ thống nhắn vào nhóm agent từ trang quản lý
# Không đặt cho agent được: căn hộ của bot lọc và các tên có nghĩa riêng trong nhóm.
RESERVED_IDS = {"filter", "main", OWNER_ID, "system", "all", "agents", "con", "nul", "prn", "aux"}
# Công cụ agent được dùng trong nhóm: chỉ đọc web, không đụng tới dữ liệu của người dùng Zalo.
ROOM_TOOLS = ("web_search", "read_web_page")
MAX_AGENTS = 12
MAX_DAILY_TOKENS = 5_000_000
EDITABLE = ("name", "role", "aliases", "enabled", "model", "thinking", "tools", "autonomy", "grow", "daily_tokens")
SOUL_FILE = "SOUL.md"


class RegistryError(ValueError):
    """Dữ liệu agent không hợp lệ; thông báo đã sẵn sàng để hiện cho người dùng."""


@dataclass(frozen=True)
class AgentProfile:
    id: str
    name: str
    role: str = ""  # một dòng: agent này giỏi gì (các agent khác và điều phối viên dựa vào đây để chọn người)
    aliases: tuple[str, ...] = ()
    enabled: bool = True
    model: str = ""  # rỗng: model chung
    thinking: str = ""  # rỗng: mức chung
    tools: tuple[str, ...] = ()
    autonomy: bool = True  # sống theo lịch riêng (đồng hồ trung tâm gọi): giờ của mình, tự xem lại, mơ, thử cách mới
    grow: bool = True  # được tự sửa phần tính cách tự phát triển (persona/); tắt thì chỉ nhớ và tự chấm
    daily_tokens: int = 60_000  # token mỗi ngày của riêng agent này; 0 = không giới hạn riêng

    @property
    def main(self) -> bool:
        return self.id == MAIN_ID

    def as_dict(self) -> dict[str, Any]:
        return {**asdict(self), "aliases": list(self.aliases), "tools": list(self.tools), "main": self.main}


DEFAULT_AGENTS = (
    AgentProfile(MAIN_ID, "Pylos", "trợ lý chính, nói chuyện với mọi người trên Zalo, nắm việc chung", ("Lila",),
                 tools=ROOM_TOOLS),
    AgentProfile("mira", "Mira", "tra cứu: tìm web, đọc bài, kiểm chứng số liệu và nguồn", tools=ROOM_TOOLS),
    AgentProfile("khoa", "Khoa", "kỹ thuật: code, sửa lỗi, tính toán, phân tích có hệ thống", tools=("read_web_page",)),
)


def slug(name: str) -> str:
    """"Bé Na 2" -> "be_na_2": tên thư mục căn hộ của agent."""
    from pylos.gate.fence.speech_limit.text_fold import fold

    text = re.sub(r"[^a-z0-9]+", "_", fold(name)).strip("_")[:24].strip("_")
    return text if re.match(r"[a-z]", text) else f"agent_{text}".strip("_")


def _line(value: Any, limit: int) -> str:
    return " ".join(str(value or "").split())[:limit]


def _strings(value: Any) -> list[str]:
    return [str(v) for v in value] if isinstance(value, (list, tuple)) else []


def _tokens(value: Any) -> int:
    try:
        return max(0, min(MAX_DAILY_TOKENS, int(value)))
    except (TypeError, ValueError):
        return AgentProfile.daily_tokens


def _parse(data: Any) -> AgentProfile | None:
    if not isinstance(data, dict) or not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", str(data.get("id") or "")):
        return None
    if data["id"] in RESERVED_IDS or not _line(data.get("name"), 30):
        return None
    thinking = str(data.get("thinking") or "")
    return AgentProfile(
        str(data["id"]), _line(data["name"], 30), _line(data.get("role"), 200),
        tuple(a for a in (_line(a, 30) for a in _strings(data.get("aliases"))[:8]) if a),
        bool(data.get("enabled", True)), _line(data.get("model"), 80),
        thinking if thinking in THINKING_LEVELS else "",
        tuple(t for t in ROOM_TOOLS if t in current_names(_strings(data.get("tools")))),
        bool(data.get("autonomy", True)), bool(data.get("grow", True)), _tokens(data.get("daily_tokens")))


class AgentRegistry:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._file = JsonObjectFile(settings.data_dir / AGENTS_FILE)

    # ---------- đọc ----------

    def all(self) -> list[AgentProfile]:
        """Mọi agent, agent chính đứng đầu."""
        stored = self._file.read().get("agents")
        if not isinstance(stored, list):
            return list(DEFAULT_AGENTS)
        found: dict[str, AgentProfile] = {}
        for item in stored:
            profile = _parse(item)
            if profile is not None:
                found.setdefault(profile.id, profile)
        main = found.pop(MAIN_ID, DEFAULT_AGENTS[0])
        return [main, *found.values()]

    def active(self) -> list[AgentProfile]:
        return [a for a in self.all() if a.enabled]

    def get(self, agent_id: str) -> AgentProfile | None:
        return next((a for a in self.all() if a.id == agent_id), None)

    # ---------- căn hộ ----------

    def workspace(self, agent_id: str) -> Path:
        return self.settings.workspace_dir if agent_id == MAIN_ID else self.settings.residents_dir / agent_id / "workspace"

    def apartment(self, agent_id: str) -> Path:
        """Căn hộ của agent: trí nhớ, tính cách tự phát triển, lịch riêng (cả agent chính) nằm ở đây, ngoài workspace."""
        return self.settings.residents_dir / agent_id

    def soul(self, agent_id: str) -> str:
        try:
            return (self.workspace(agent_id) / SOUL_FILE).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return ""

    # ---------- sửa (chỉ trang quản lý) ----------

    def _save(self, agents: list[AgentProfile]) -> None:
        self._file.write({"agents": [{k: v for k, v in a.as_dict().items() if k != "main"} for a in agents]})

    def _check(self, profile: AgentProfile, others: list[AgentProfile]) -> None:
        from pylos.gate.fence.speech_limit.text_fold import fold

        taken = {fold(n): a.name for a in others for n in (a.name, a.id, *a.aliases)}
        for name in (profile.name, *profile.aliases):
            if not re.search(r"\w", name) or re.search(r"[@:,\n]", name):
                raise RegistryError(f"Tên \"{name}\" không dùng được: chỉ gồm chữ, số, dấu cách.")
            if fold(name) in RESERVED_IDS or fold(name) in ("chu", "chu he thong", "ca nhom"):
                raise RegistryError(f"Tên \"{name}\" đã được hệ thống dùng, chọn tên khác nhé.")
            if fold(name) in taken:
                raise RegistryError(f"Tên \"{name}\" trùng với {taken[fold(name)]}: agent không biết ai đang được gọi.")

    def create(self, *, name: str, role: str = "", aliases: Any = (), model: str = "", thinking: str = "",
               tools: Any = ROOM_TOOLS, soul: str = "") -> AgentProfile:
        agents = self.all()
        if len(agents) >= MAX_AGENTS:
            raise RegistryError(f"Tối đa {MAX_AGENTS} agent.")
        base = agent_id = slug(_line(name, 30))
        number = 2
        # Căn hộ cũ của agent đã xoá vẫn còn đó: đặt thư mục khác để không đè lên.
        while agent_id in RESERVED_IDS or any(a.id == agent_id for a in agents) or (self.settings.residents_dir / agent_id).exists():
            agent_id, number = f"{base}_{number}", number + 1
        profile = _parse({"id": agent_id, "name": name, "role": role, "aliases": aliases, "model": model,
                          "thinking": thinking, "tools": tools})
        if profile is None:
            raise RegistryError("Agent phải có tên.")
        self._check(profile, agents)
        folder = self.workspace(agent_id)
        atomic_write_text(folder / SOUL_FILE, (soul.strip() or default_soul(profile)) + "\n")
        atomic_write_text(folder.parent / "__init__.py", f'"""Căn hộ của agent {agent_id} (tạo từ trang quản lý)."""\n')
        self._save([*agents, profile])
        return profile

    def update(self, agent_id: str, changes: dict[str, Any]) -> AgentProfile:
        agents = self.all()
        current = next((a for a in agents if a.id == agent_id), None)
        if current is None:
            raise KeyError(agent_id)
        fields = {k: v for k, v in changes.items()
                  if k in EDITABLE and v is not None}
        updated = _parse({**current.as_dict(), **fields})
        if updated is None:
            raise RegistryError("Agent phải có tên.")
        if (updated.name, updated.aliases) != (current.name, current.aliases):
            self._check(updated, [a for a in agents if a.id != agent_id])
        self._save([updated if a.id == agent_id else a for a in agents])
        return updated

    def remove(self, agent_id: str) -> None:
        """Bỏ khỏi sổ; căn hộ (SOUL.md) giữ nguyên trên đĩa."""
        agents = self.all()
        if agent_id == MAIN_ID:
            raise RegistryError("Pylos là agent chính, không xoá được. Muốn nó im trong nhóm agent thì tắt nó đi.")
        if all(a.id != agent_id for a in agents):
            raise KeyError(agent_id)
        self._save([a for a in agents if a.id != agent_id])


def default_soul(profile: AgentProfile) -> str:
    return (f"# {profile.name}\n\nBạn là {profile.name}, một agent của PyloS. Việc của bạn: {profile.role or 'giúp các agent khác'}.\n\n"
            "- Nói ngắn gọn, tự nhiên, đúng chuyên môn của mình.\n- Không chắc thì nói không chắc, không bịa.\n")


__all__ = ["AgentProfile", "AgentRegistry", "DEFAULT_AGENTS", "MAIN_ID", "OWNER_ID", "ROOM_TOOLS", "RegistryError",
           "default_soul", "slug"]
