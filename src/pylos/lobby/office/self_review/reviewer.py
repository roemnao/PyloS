"""Chạy việc tự đánh giá cho bot: lệnh /evaluate, /adapt và lịch tự gọi chạy ngầm (chỉ ghi log, không nhắn Zalo)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from pylos.lobby.dispatch.clock.vietnam_time import now_ms
from pylos.lobby.dispatch.shared.data_stores import people_in
from pylos.lobby.office.model_calls.call_trace import trace_chat, trace_message

from . import experience
from .review_state import INTERVALS_MS, LEVELS, OFF, ReviewState

log = logging.getLogger(__name__)

TICK_SECONDS = 60  # lịch tự gọi: bao lâu xét một lần
LEVEL_TEXT = {"high": "mỗi 3 giờ", "medium": "mỗi 12 giờ", "low": "mỗi 24 giờ", OFF: "không tự gọi"}
EVALUATE_USAGE = ('Dùng /evaluate main hoặc /evaluate filter; thêm explain "lỗi" để tự ghi một lỗi, '
                  'ví dụ /evaluate main explain "trả lời quá dài".')
ADAPT_USAGE = "Dùng /adapt high (3 giờ), medium (12 giờ), low (24 giờ) hoặc none (tắt)."
_QUOTES = "\"'“”‘’ "


class SelfReviewer:
    def __init__(self, bot: Any, state: ReviewState) -> None:
        self.bot = bot
        self.state = state
        self.tasks: dict[str, asyncio.Task[None]] = {}  # lượt do chủ bot gọi, mỗi bot (main|filter) một lượt
        self._locks = {target: asyncio.Lock() for target in experience.TARGETS}

    # ---------- lệnh ----------

    def adapt(self, chat_id: str, arg: str) -> str:
        level = arg.strip()
        if not level:
            return f"Tự đánh giá ở chat này: {LEVEL_TEXT[self.state.level(chat_id)]}. {ADAPT_USAGE}"
        if level not in LEVELS:
            return ADAPT_USAGE
        self.state.set_level(chat_id, level, now_ms())
        if level == OFF:
            return "Đã tắt tự đánh giá ở chat này."
        return f"Đã bật tự đánh giá {LEVEL_TEXT[level]} cho chat này (chạy ngầm, chỉ ghi vào log)."

    def evaluate(self, chat_id: str, raw: str, quoted: str = "") -> str:
        """Chạy nền (gọi AI lâu, không được chặn việc nhận tin); trả câu báo ngay cho người ra lệnh."""
        parts = raw.split(maxsplit=2)
        target = parts[0].lower() if parts else ""
        if target not in experience.TARGETS:
            return EVALUATE_USAGE
        explanation = ""
        if len(parts) > 1:
            explanation = parts[2].strip(_QUOTES) if len(parts) > 2 else ""
            if parts[1].lower() != "explain" or not explanation:
                return EVALUATE_USAGE
        running = self.tasks.get(target)
        if (running is not None and not running.done()) or (not explanation and self._locks[target].locked()):
            return f"Đang đánh giá {target} rồi, chờ xong đã."
        if not explanation:
            if getattr(self.bot.agent, "review", None) is None:
                return "Chưa có GEMINI_API_KEY nên chưa tự đánh giá được."
            if self.bot._over_budget():
                return "Đã hết hạn mức token hôm nay, mai thử lại nhé."
        count = self.bot.settings.evaluate_messages
        if explanation and quoted:  # tin được dẫn có thể cũ hơn các tin gần đây
            count = max(count, experience.QUOTE_SEARCH)
        records = self.bot.memory.history_for_review(chat_id, count)
        if explanation:
            job = self._explain(chat_id, target, records, explanation, quoted)
            answer = f"Đang ghi lỗi bạn chỉ ra ({target})..."
        else:
            if not records:
                return "Chat này chưa có tin nào để xem lại."
            job = self._manual(chat_id, target, records)
            answer = f"Đang xem lại {len(records)} tin gần nhất của chat này ({target})..."
        self.tasks[target] = asyncio.create_task(job, name=f"evaluate-{target}")
        return answer

    # ---------- một lượt đánh giá ----------

    def _workspace_and_rules(self, target: str) -> tuple[Any, str]:
        bot = self.bot
        if target == "main":
            docs = [text for name, text in bot.prompts.workspace_docs() if name != experience.EXPERIENCE_NAME]
            return bot.settings.workspace_dir, "\n\n".join([bot.prompts.system_text(), *docs])
        docs = [text for name, text in bot.instructions.docs() if name != experience.EXPERIENCE_NAME]
        return bot.settings.filter_workspace_dir, "\n\n".join(docs)

    async def _ask(self, system: str, content: str) -> dict[str, Any]:
        data, tokens = await self.bot.agent.review(system, content)
        self.bot.usage.add(tokens)
        self.bot.stats.incr("tokens", tokens)
        return data

    def _names(self, records: list[dict[str, Any]]) -> dict[str, str]:
        return people_in(records, self.bot._self_identity()[0])

    async def _review(self, target: str, records: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
        """(phân tích các lỗi mới đã ghi, phân tích các lỗi do luật trong code: chỉ báo, không ghi)."""
        workspace, rules = self._workspace_and_rules(target)
        names = self._names(records)
        system, content = experience.build_prompt(target, records, rules, experience.read_experience(workspace), names)
        found = experience.check_errors(target, records, await self._ask(system, content))
        if found:  # xét lại từng lỗi trước khi ghi: ghi nhầm thì bot học sai
            data = await self._ask(*experience.build_verify_prompt(target, records, found, rules, names))
            kept = experience.confirmed(found, data)
            log.info("Tự đánh giá %s: nêu %d lỗi, xác nhận %d", target, len(found), len(kept))
            found = kept
        added = [c.analysis for c in found if not c.by_rule and experience.add_errors(workspace, [(c.example, c.analysis)])]
        return added, [c.analysis for c in found if c.by_rule]

    async def _manual(self, chat_id: str, target: str, records: list[dict[str, Any]]) -> None:
        trace_chat(chat_id)
        trace_message()
        try:
            async with self._locks[target]:
                added, by_rule = await self._review(target, records)
            self.state.mark_read(chat_id, target, int(records[-1].get("t") or 0))
            log.info("Tự đánh giá %s ở chat %s: đọc %d tin, ghi %d lỗi mới", target, chat_id, len(records), len(added))
            if added:
                lines = "\n".join(f"{i}. {analysis}" for i, analysis in enumerate(added, 1))
                text = f"Đã ghi {len(added)} lỗi mới vào experience.md ({target}):\n{lines}"
            else:
                text = f"Đã xem lại {len(records)} tin ({target}): không thấy lỗi mới."
            if by_rule:
                text += ("\nLỗi do luật trong code, bộ lọc AI không tự sửa được (không ghi vào experience.md):\n"
                         + "\n".join(f"- {analysis}" for analysis in by_rule))
        except experience.NothingToReview as exc:
            self.state.mark_read(chat_id, target, int(records[-1].get("t") or 0))
            text = f"Chưa đánh giá được: {exc}."
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - lỗi đánh giá không được làm sập bot
            log.exception("Tự đánh giá %s lỗi ở chat %s", target, chat_id)
            text = "Tự đánh giá bị lỗi, thử lại sau nhé (xem log)."
        await self.bot._send(chat_id, text, split=False)

    async def _explain(self, chat_id: str, target: str, records: list[dict[str, Any]], explanation: str,
                       quoted: str) -> None:
        """Lỗi do chủ bot chỉ ra: nhờ model tìm ví dụ và viết gọn; không được thì ghi nguyên lời giải thích."""
        trace_chat(chat_id)
        trace_message()
        try:
            entry = None
            if getattr(self.bot.agent, "review", None) is not None and not self.bot._over_budget():
                workspace, rules = self._workspace_and_rules(target)
                try:
                    system, content = experience.build_explain_prompt(
                        target, records, rules, explanation, quoted, recent=self.bot.settings.evaluate_messages,
                        names=self._names(records))
                    found = experience.parse_errors(await self._ask(system, content))
                    entry = found[0] if found else None
                except Exception:  # noqa: BLE001 - lời chủ bot không được mất vì AI lỗi
                    log.exception("Không nhờ được AI viết lỗi %s ở chat %s, ghi nguyên lời giải thích", target, chat_id)
            workspace = self.bot.settings.workspace_dir if target == "main" else self.bot.settings.filter_workspace_dir
            entry = entry or experience.verbatim_entry(explanation, quoted)
            added = experience.add_errors(workspace, [entry], same_example_ok=True)
            log.info("Chủ bot ghi lỗi %s ở chat %s: %s", target, chat_id, entry[1])
            text = (f"Đã ghi vào experience.md ({target}): {entry[1]}" if added
                    else f"Lỗi này đã có trong experience.md ({target}).")
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.exception("Không ghi được lỗi %s ở chat %s", target, chat_id)
            text = "Chưa ghi được lỗi, xem log nhé."
        await self.bot._send(chat_id, text, split=False)

    # ---------- tự gọi theo lịch ----------

    async def run_schedule(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            try:
                await self.run_due()
            except Exception:  # noqa: BLE001 - lịch phải chạy tiếp
                log.exception("Lỗi ở lịch tự đánh giá")
            try:
                await asyncio.wait_for(stop.wait(), TICK_SECONDS)
            except asyncio.TimeoutError:
                pass

    async def run_due(self, now: int | None = None) -> None:
        """Chạy các chat đã tới hạn. Hết hạn mức token thì để nguyên, lần xét sau làm tiếp."""
        now = now_ms() if now is None else now
        if getattr(self.bot.agent, "review", None) is None:
            return
        for chat_id in list(self.state.all()):
            level = self.state.level(chat_id)
            if level == OFF or now - int(self.state.all()[chat_id].get("last_run") or 0) < INTERVALS_MS[level]:
                continue
            finished = [await self._auto(chat_id, target) for target in experience.TARGETS]
            if all(finished):
                self.state.mark_run(chat_id, now)

    async def _auto(self, chat_id: str, target: str) -> bool:
        """Đọc mọi tin mới từ lần đọc trước, chia lô cho vừa một lần hỏi. False: dừng vì hết hạn mức token."""
        trace_chat(chat_id)
        trace_message()
        async with self._locks[target]:
            records = self.bot.memory.since(chat_id, self.state.read_until(chat_id, target))
            read = added = 0
            for batch in experience.batches(target, records, self._names(records)):
                if self.bot._over_budget():
                    return False
                try:
                    added += len((await self._review(target, batch))[0])
                except experience.NothingToReview:
                    pass
                except asyncio.CancelledError:
                    raise
                except Exception:  # noqa: BLE001 - giữ mốc đã đọc: quãng sau đọc lại phần này
                    log.exception("Tự đánh giá ngầm %s lỗi ở chat %s", target, chat_id)
                    break
                read += len(batch)
                self.state.mark_read(chat_id, target, int(batch[-1].get("t") or 0))
        log.info("Tự đánh giá ngầm %s ở chat %s: đọc %d tin mới, ghi %d lỗi", target, chat_id, read, added)
        return True
