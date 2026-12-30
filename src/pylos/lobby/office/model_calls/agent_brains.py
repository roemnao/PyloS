"""Mỗi agent một bộ não riêng: khoá API riêng, hạn mức riêng, lỗi riêng.

Agent có khoá riêng (agent_keys.py) thì có client Gemini của riêng nó: token không cộng vào hạn mức chung, model lỗi hay hết hạn mức
của khoá này không làm ai khác phải nghỉ. Agent chưa có khoá thì dùng não chung (bot.agent) và chịu thêm hạn mức chung, nhưng lỗi của
nó vẫn chỉ mình nó nghỉ."""

from __future__ import annotations

import logging
from typing import Any, Callable

from pylos.lobby.dispatch.clock.vietnam_time import now_ms, today_vn
from pylos.lobby.dispatch.registry.agent_registry import AgentProfile
from pylos.lobby.office.model_calls.agent_keys import AgentKeys

log = logging.getLogger(__name__)

ERROR_REST_MS = 60 * 1000  # model lỗi: agent đó nghỉ một phút, không gọi dồn
# Mỗi hạn mức ngày (của agent, của nhóm trên khoá chung) chia hai phần để không bên nào ăn hết của bên kia: việc chạy ngầm (mơ, tự xem
# lại, giờ của riêng mình...) được chừng này, agent nói chuyện với nhau được phần còn lại. Chủ gọi thì dùng được cả hạn mức.
BACKGROUND_SHARE = 0.4
BUDGET_SHARE = 1 / 2  # hạn mức chung của cả hệ thống đã dùng quá chừng này thì việc chạy ngầm nhường cho người dùng Zalo


class AgentBrains:
    """`make(key, settings)` dựng một agent Gemini cho khoá đó (nơi gọi đưa vào, test thay bằng đồ giả)."""

    def __init__(self, bot: Any, keys: AgentKeys, make: Callable[[str, Any], Any], clock: Callable[[], int] = now_ms) -> None:
        self.bot = bot
        self.keys = keys
        self.clock = clock
        self._make = make
        self._own: dict[str, tuple[str, Any, Any]] = {}  # agent -> (khoá, settings lúc dựng, não)
        self.rest_until: dict[str, int] = {}
        self.day = today_vn()
        self.used: dict[str, dict[str, Any]] = {}  # agent -> {tokens, messages, own, background, last} của hôm nay

    # ---------- não ----------

    def has_own(self, agent_id: str) -> bool:
        key = self.keys.get(agent_id)
        return bool(key) and key != self.bot.settings.gemini_api_key  # dán lại khoá chung thì vẫn là khoá chung

    def of(self, agent_id: str) -> Any:
        if not self.has_own(agent_id):
            self._own.pop(agent_id, None)
            return self.bot.agent
        key, settings = self.keys.get(agent_id), self.bot.settings
        held = self._own.get(agent_id)
        if held is None or held[0] != key or held[1] is not settings:
            brain = self._make(key, settings)
            if hasattr(brain, "tracer"):
                brain.tracer = getattr(self.bot.agent, "tracer", None)
            self._own[agent_id] = held = (key, settings, brain)
            self.rest_until.pop(agent_id, None)  # khoá mới: thử ngay
            log.info("Agent %s dùng khoá API riêng", agent_id)
        return held[2]

    # ---------- hạn mức ----------

    def _roll(self) -> None:
        if today_vn() != self.day:
            self.day, self.used = today_vn(), {}

    def count(self, agent_id: str, tokens: int, *, message: bool = False, background: bool = False) -> None:
        self._roll()
        tokens = max(0, int(tokens or 0))
        row = self.used.setdefault(agent_id, {"tokens": 0, "messages": 0})
        row["tokens"] = int(row.get("tokens") or 0) + tokens
        if message:
            row["messages"] = int(row.get("messages") or 0) + 1
            row["last"] = self.clock()
        if background:
            row["background"] = int(row.get("background") or 0) + tokens
        if self.has_own(agent_id):
            row["own"] = int(row.get("own") or 0) + tokens
        elif tokens:  # dùng khoá chung thì cộng vào hạn mức ngày của cả hệ thống
            self.bot.usage.add(tokens)
            self.bot.stats.incr("tokens", tokens)

    def _sum(self, field: str) -> int:
        self._roll()
        return sum(int(row.get(field) or 0) for row in self.used.values())

    def tokens_of(self, agent_id: str, field: str = "tokens") -> int:
        self._roll()
        return int(self.used.get(agent_id, {}).get(field) or 0)

    def shared_tokens(self) -> int:
        """Token hôm nay của cả nhóm trên khoá chung."""
        return self._sum("tokens") - self._sum("own")

    def _shared_background(self) -> int:
        self._roll()
        return sum(min(int(r.get("background") or 0), int(r.get("tokens") or 0) - int(r.get("own") or 0)) for r in self.used.values())

    def shared_blocked(self, group_limit: int) -> str:
        """Lý do khoá chung đang không dùng được cho nhóm agent; rỗng nếu còn dùng được."""
        if self.bot._over_budget():
            return "hết hạn mức token chung hôm nay"
        if group_limit and self.shared_tokens() >= group_limit:
            return "hết hạn mức token hôm nay của nhóm agent"
        return ""

    def blocked(self, agent: AgentProfile, group_limit: int) -> str:
        """Lý do agent NÀY phải nghỉ; rỗng nếu còn nói được. Không xét tới agent khác, trừ phần khoá chung phải chia nhau."""
        if agent.daily_tokens and self.tokens_of(agent.id) >= agent.daily_tokens:
            return "hết hạn mức token hôm nay của mình"
        if not self.has_own(agent.id) and (why := self.shared_blocked(group_limit)):
            return why
        if self.clock() < self.rest_until.get(agent.id, 0):
            return "model vừa lỗi, nghỉ một phút"
        return ""

    def background_blocked(self, agent: AgentProfile, group_limit: int) -> str:
        """Như blocked, nhưng cho việc chạy ngầm: chỉ được dùng một phần hạn mức, để dành cho lúc có người gọi."""
        if why := self.blocked(agent, group_limit):
            return why
        if agent.daily_tokens and self.tokens_of(agent.id, "background") >= agent.daily_tokens * BACKGROUND_SHARE:
            return "đã dùng hết phần token cho việc riêng hôm nay"
        if self.has_own(agent.id):
            return ""
        budget = self.bot.settings.daily_token_budget
        if budget and self.bot.usage.used_today() >= budget * BUDGET_SHARE:
            return "khoá chung đã dùng quá nửa hạn mức, để dành cho nói chuyện"
        if group_limit and self._shared_background() >= group_limit * BACKGROUND_SHARE:
            return "nhóm agent đã dùng hết phần token cho việc riêng hôm nay"
        return ""

    def chat_blocked(self, agent: AgentProfile, group_limit: int) -> str:
        """Agent nói chuyện với nhau (chủ không gọi): chừa lại phần cho việc riêng và cho lúc chủ gọi."""
        share = 1 - BACKGROUND_SHARE
        talked = self.tokens_of(agent.id) - self.tokens_of(agent.id, "background")
        shared = 0 if self.has_own(agent.id) else self.shared_tokens() - self._shared_background()
        if (agent.daily_tokens and talked >= agent.daily_tokens * share) or (group_limit and shared >= group_limit * share):
            return "hôm nay đã nói đủ phần token, bạn gọi thì vẫn trả lời"
        return ""

    def rest(self, agent_id: str) -> None:
        self.rest_until[agent_id] = self.clock() + ERROR_REST_MS


__all__ = ["AgentBrains", "ERROR_REST_MS"]
