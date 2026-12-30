"""Lõi bot: quyết định có trả lời tin hay không, xếp hàng theo từng chat và gửi trả lời."""

from __future__ import annotations

import asyncio
import dataclasses
import logging
import re
import time
import unicodedata
from dataclasses import dataclass
from typing import Any, Protocol

from pylos.residential.residents.filter.instructions import FilterInstructions, Profile
from pylos.residential.residents.pylos import Agent, PromptBuilder, ToolContext, Turn
from pylos.gate.fence.speech_limit.conversation import addressees, called_people, transcript
from pylos.gate.side_gate.owner_commands.owner_commands import CommandHandler, parse_reply_command
from pylos.lobby.dispatch.permissions.roles import LEADER, OWNER, role_of
from pylos.lobby.dispatch.registry.agent_registry import MAIN_ID
from pylos.lobby.dispatch.shared.config import Settings
from pylos.gate.fence.speech_limit.message_filter import Decision, MessageFilter
from pylos.gate.main_gate.zalo.mention_tags import add_tags
from pylos.gate.fence.token_limit.rate_limiter import RateLimiter
from pylos.lobby.dispatch.shared.storage import MODE_ALL, MODEL_FIXED, ActiveModelStore, ActivityStore, FailedStore, GroupStore, HistoryStore, MemoryDataStore, SeenStore, StateStore, StatsStore, UsageStore
from pylos.gate.main_gate.media.media_fetch import Limits, MediaError, MediaFile, fetch_attachment
from pylos.gate.main_gate.media.media_store import MediaStore
from pylos.gate.main_gate.media.document_fetch import fetch_document
from pylos.lobby.office.agent_tools import OutgoingFile, OutgoingImage, create_image, documents, glossary_terms, web_reader
from pylos.lobby.dispatch.shared.long_term_memory import LongTermMemory
from pylos.lobby.office.documents import files as doc_files
from pylos.lobby.office.documents import reader as doc_reader
from pylos.lobby.office.self_review.review_state import OFF, ReviewState
from pylos.lobby.office.self_review.reviewer import LEVEL_TEXT, SelfReviewer
from pylos.lobby.office.documents.files import DocError
from pylos.lobby.office.model_calls.call_trace import CallTrace, trace_chat, trace_message
from pylos.residential.residents.pylos.gemini_agent import MediaRef
from pylos.gate.main_gate.zalo.reply_formatting import split_message, split_reply, to_plain_text
from pylos.lobby.dispatch.clock.vietnam_time import now_ms
from pylos.gate.main_gate.zalo import IncomingMessage, ZaloError, ZaloUnsupported, parse_updates
from pylos.lobby.dispatch.shared.data_stores import DailyCounter, clip_words, memory_line, people_in
from pylos.lobby.dispatch.shared.userdata_paths import EVALUATION_STATE_FILE, WEB_SEARCH_USAGE_FILE, BOT_STATUS_FILE, CHAT_ACTIVITY_FILE, DAILY_STATS_FILE, FAILED_REPLIES_FILE, GROUP_SETTINGS_FILE, PROCESSED_IDS_FILE, TOKEN_USAGE_FILE

log = logging.getLogger(__name__)

ERROR_REPLY = "Xin lỗi, mình đang gặp lỗi, bạn thử lại sau nhé."
NON_TEXT_REPLY = "Hiện mình chỉ đọc được tin nhắn chữ."
MEDIA_TOO_LARGE_REPLY = "File quá lớn (tối đa {mb} MB), bạn gửi bản nhỏ hơn giúp mình nhé."
MEDIA_UNSUPPORTED_REPLY = "Mình chưa xem được loại tệp này."
MEDIA_FAILED_REPLY = "Mình không tải được file, bạn gửi lại giúp mình nhé."
MEDIA_LABELS = {"photo": "ảnh", "video": "video", "voice": "ghi âm"}
BARE_CALL_TEXT = "(gọi bạn, không viết gì thêm)"  # nội dung ghi vào session khi tin chỉ có @tag hoặc từ gọi bot
BARE_CALL_NOTE = (
    "[Ghi chú của hệ thống: người này chỉ gọi bạn chứ không viết nội dung. Hãy dựa vào tin họ đang trả lời (nếu có) và "
    "các tin gần đây: có câu hỏi hay việc dở dang thì trả lời luôn, không thì đáp ngắn gọn, tự nhiên theo chuyện đang "
    "nói. Đừng lặp lại nguyên văn câu bạn đã nói.]"
)
CONVERSATION_LINES = 40  # số tin gần nhất dùng để biết ai đang nói chuyện với ai
SCENE_TEXT = (
    "Chuyện gần đây trong nhóm (\"[A → B]\" là A nói với B), chỉ để hiểu ngữ cảnh: đừng trả lời thay hay bình luận những "
    "tin không gửi cho bạn, đừng gán lời người này cho người khác."
)
# Lời dặn chỉ gửi ở lượt này khi tin có vẻ đang giải thích một từ: model hay quên tự ghi nếu không được nhắc.
TEACHING_NOTE = (
    "[Ghi chú của hệ thống: tin này có thể đang giải thích một từ hay tên riêng của nhóm. Nếu đúng vậy, gọi "
    "ghi_khai_niem NGAY trong lượt này rồi mới trả lời, không đợi ai nhờ. Nếu không phải thì bỏ qua ghi chú này.]"
)
_TEACHING = re.compile(
    r"nghĩa là|có nghĩa|tức là|gọi là|viết tắt|định nghĩa|giải thích|(?:để|đê) (?:t|tao|tui|tớ|mình) (?:kể|nói)"
    r"|^\W*(?:\w+\W+){0,3}?\w+ là (?!gì|sao|ai)", re.IGNORECASE)
_ASKED_BACK = re.compile(r"không nắm|không biết|không rõ|chưa nghe|là gì", re.IGNORECASE)


def looks_like_teaching(text: str, last_reply: str = "") -> bool:
    """Tin có dấu hiệu giải thích ("X là...", "để t kể..."), hoặc trả lời câu bot vừa bảo không biết."""
    text = unicodedata.normalize("NFC", text or "")
    if len(text.split()) < 3 or text.rstrip().endswith("?"):
        return False
    return bool(_TEACHING.search(text)) or bool(_ASKED_BACK.search(unicodedata.normalize("NFC", last_reply)))


QUOTE_CHARS = 1000  # tin được trả lời: chỉ đưa cho AI từng này ký tự
NO_OWNER_HINT = (
    "Bot chưa có chủ. Nếu bạn là người cài bot, hãy điền OWNER_ZALO_ID={user_id} "
    "vào src/pylos/management/owner/secrets/settings.env (hoặc trang Cài đặt) rồi khởi động lại bot."
)
BUDGET_NOTICE = (
    "Đã dùng hết hạn mức token hôm nay. Đến hết ngày, mình chỉ trả lời "
    "những tin gọi mình (chế độ default)."
)
# Tin riêng chỉ gồm mã 6 số (hoặc "/lienket 123456"): liên kết Zalo với tài khoản trên web app.
LINK_CODE = re.compile(r"^\s*(?:/?li[eê]n\s*k[eế]t\s*:?\s*)?(\d{6})\s*$", re.IGNORECASE)
LINK_OFFLINE = "Chưa liên kết được vì không kết nối được máy chủ. Bạn thử gửi lại mã sau ít phút nhé."
# Tool gửi lệnh cho bot lịch trên web: ghi thêm bước "bot lịch" vào session.


class ZaloSender(Protocol):
    async def send_message(self, chat_id: str, text: str) -> Any: ...
    async def send_chat_action(self, chat_id: str, action: str = "typing") -> Any: ...


@dataclass(frozen=True)
class Job:
    msg: IncomingMessage


class Bot:
    def __init__(
        self,
        settings: Settings,
        zalo: ZaloSender,
        agent: Agent,
        prompts: PromptBuilder,
        tool_names: list[str] | None = None,
        *,
        send_retries: int = 3,
        retry_delay: float = 1.0,
    ) -> None:
        self.settings = settings
        self.zalo = zalo
        self.agent = agent
        self.prompts = prompts
        self.tool_names = tool_names or []
        self.send_retries = send_retries
        self.retry_delay = retry_delay

        data = settings.data_dir
        self.groups = GroupStore(data / GROUP_SETTINGS_FILE, settings.allowed_chat_ids)
        self.seen = SeenStore(settings.system_dir / PROCESSED_IDS_FILE)
        self.history = HistoryStore(settings.huts_dir, keep=max(200, settings.history_turns * 4))
        self.state = StateStore(settings.system_dir / BOT_STATUS_FILE)
        self.usage = UsageStore(data / TOKEN_USAGE_FILE)
        self.failed = FailedStore(data / FAILED_REPLIES_FILE)
        self.stats = StatsStore(data / DAILY_STATS_FILE)
        self.activity = ActivityStore(data / CHAT_ACTIVITY_FILE)
        self.memory = MemoryDataStore(settings.huts_dir, keep=settings.memorydata_keep)
        if hasattr(agent, "tracer"):
            agent.tracer = CallTrace(lambda: self.settings)
        self.instructions = FilterInstructions(settings.filter_workspace_dir)
        self.filter = MessageFilter(settings, agent, self._self_identity, self.instructions.text,
                                    self.instructions.shift_guide)
        self.filter.long_memory = self.long_memory = LongTermMemory(settings.huts_dir)
        glossary_terms.configure(settings)
        self.active_models = ActiveModelStore(settings.huts_dir)
        self.commands = CommandHandler(
            self.groups, self.history, self.usage, settings.bot_triggers, settings.daily_token_budget,
            allow_all=settings.allow_all_chats, active_models=self.active_models,
        )
        self.user_limiter = RateLimiter(settings.user_rate_per_min)
        self.media = MediaStore(settings.huts_dir, settings.media_keep_hours)
        self.web_searches = DailyCounter(data / WEB_SEARCH_USAGE_FILE)
        self._grounding_off_until = 0.0  # monotonic: trước mốc này không gọi Google Search của Gemini
        web_reader.configure(settings)
        self.media_limiter = RateLimiter(settings.user_media_per_hour, window=3600)
        try:
            self.media.prune()  # dọn tệp quá hạn của lần chạy trước
        except OSError as exc:
            log.warning("Không dọn được thư mục media: %s", exc)
        self.chat_limiter = RateLimiter(settings.chat_rate_per_min)

        self.started_at_ms = now_ms()
        self.state.update(started_at=self.started_at_ms)
        self._queues: dict[str, asyncio.Queue[Job]] = {}
        self._workers: dict[str, asyncio.Task[None]] = {}
        self._warned_no_owner: set[str] = set()
        self._hinted: set[str] = set()
        self._send_locks: dict[str, asyncio.Lock] = {}  # hai câu trả lời cùng chat không xen kẽ
        self._archive_tasks: dict[str, asyncio.Task[None]] = {}  # đang tóm tắt + cất memorydata ngày cũ của chat
        self._archive_failures: dict[str, tuple[int, float]] = {}  # chat -> (số lần tóm tắt lỗi, monotonic được thử lại)
        self.room: Any = None  # nhóm agent (common_room/chat_room), command_line gắn vào khi bot chạy thật
        self.reviewer = SelfReviewer(self, ReviewState(data / EVALUATION_STATE_FILE))  # /evaluate, /adapt
        self.commands.extra_status = self._status_lines

    def apply_settings(self, settings: Settings) -> None:
        """Áp cấu hình mới khi đang chạy (đổi trong trang quản lý), không cần khởi động lại."""
        self.settings = settings
        self.filter.settings = settings
        self.memory.keep = settings.memorydata_keep
        self.history.keep = max(200, settings.history_turns * 4)
        self.commands.triggers = settings.bot_triggers
        self.commands.daily_budget = settings.daily_token_budget
        self.commands.allow_all = settings.allow_all_chats
        self.user_limiter.per_minute = settings.user_rate_per_min
        self.media.keep_seconds = settings.media_keep_hours * 3600
        web_reader.configure(settings)
        create_image.configure(settings)
        documents.configure(settings)
        glossary_terms.configure(settings)
        self.media_limiter.per_minute = settings.user_media_per_hour
        self.chat_limiter.per_minute = settings.chat_rate_per_min
        if settings.allowed_chat_ids:
            self.groups.allow_seed(settings.allowed_chat_ids)
        model_calls = getattr(self.agent, "model_calls", None)
        if model_calls is not None:
            model_calls.update(settings)  # key đổi ở trang Cài đặt có hiệu lực ngay
        configure = getattr(self.agent, "configure", None)
        if configure is not None:
            configure(model=settings.gemini_model, max_tool_rounds=settings.max_tool_rounds,
                      max_output_tokens=settings.max_output_tokens, timeout_seconds=settings.llm_timeout_seconds,
                      thinking_level=settings.thinking_level, fallback_models=settings.fallback_models,
                      model_retry_minutes=settings.model_retry_minutes)

    def _status_lines(self, chat_id: str) -> list[str]:
        """Dòng thêm của /status: model sẽ trả lời tin kế của chat này và mức tự đánh giá."""
        held = self.active_models.get(chat_id)
        model = held.get("model") or self.settings.gemini_model
        thinking = (held.get("thinking") if held else self.settings.thinking_level) or "model tự quyết"
        source = f"hồ sơ {held.get('profile') or '?'}" if held else "cấu hình chung"
        return [f"Model: {model} ({source}, thinking {thinking})",
                f"Tự đánh giá (/adapt): {LEVEL_TEXT[self.reviewer.state.level(chat_id)]}"]

    def _chat_name(self, msg: IncomingMessage) -> str:
        label = self.groups.get(msg.chat_id).label
        if label:
            return label
        lookup = getattr(self.zalo, "chat_name", None)
        name = lookup(msg.chat_id) if lookup is not None else ""
        return name or ("" if msg.is_group else msg.from_name)

    # ---------- nhận tin ----------

    async def handle_payload(self, payload: Any) -> None:
        """Điểm vào chung cho polling và webhook. Chỉ lọc và xếp hàng, không chờ Gemini."""
        for msg in parse_updates(payload):
            try:
                await self.handle_message(msg)
            except Exception:
                log.exception("Lỗi khi xử lý tin %s", msg.dedupe_key)

    async def handle_message(self, msg: IncomingMessage) -> None:
        if msg.from_is_bot:
            return
        key = msg.dedupe_key
        if key in self.seen:
            log.debug("Bỏ qua tin trùng %s", key)
            return
        self.seen.add(key)
        # Tin gửi lúc bot đang tắt thì bỏ qua (đã chốt trong PLAN.md).
        if msg.date_ms is not None and msg.date_ms < self.started_at_ms:
            log.info("Bỏ qua tin cũ từ lúc bot tắt: chat=%s", msg.chat_id)
            return
        self.state.update(last_message_at=now_ms())
        self.stats.incr("received")
        self.activity.touch(msg.chat_id, msg.chat_type, msg.from_name)

        is_owner = self._is_owner(msg.from_id)
        if not self.settings.owner_zalo_id and msg.from_id not in self._warned_no_owner:
            self._warned_no_owner.add(msg.from_id)
            log.warning(
                "OWNER_ZALO_ID chưa đặt. Tin từ from_id=%s (%s), chat_id=%s (%s). "
                "Nếu đây là bạn, điền from_id vào OWNER_ZALO_ID trong src/pylos/management/owner/secrets/settings.env rồi khởi động lại.",
                msg.from_id, msg.from_name, msg.chat_id, msg.chat_type,
            )

        if not msg.is_group and msg.is_text and await self._maybe_link(msg):
            return

        # Trả lời tin trong nhóm thì Zalo tự chèn "@Tên người đó" vào đầu (bot hay người khác): bỏ đi mới nhận ra lệnh.
        cmd = parse_reply_command(self.filter.strip_self_mention((msg.text or "").strip()))
        if cmd is not None:
            # Chưa đặt chủ bot thì chỉ cho /id để lấy ID. Owner dùng được ở mọi chat; người khác chỉ ở chat đã được phép
            # (ở chat chưa được phép bot im lặng như thường), và mỗi lệnh tự kiểm tra vai trò.
            if is_owner or (cmd.name == "id" and not self.settings.owner_zalo_id) or self._chat_allowed(msg, False):
                members = await self._members(msg.chat_id) if cmd.name in ("leader", "add", "remove", "team") and msg.is_group else {}
                role = self._role(msg, is_owner)
                if cmd.name == "evaluate" and role == OWNER:
                    quoted = msg.quote.text if msg.quote is not None else ""
                    reply = self.reviewer.evaluate(msg.chat_id, cmd.raw, quoted)
                elif cmd.name == "adapt" and role == OWNER:
                    reply = self.reviewer.adapt(msg.chat_id, cmd.arg)
                else:
                    if cmd.name == "deny" and role == OWNER:
                        self.reviewer.state.set_level(msg.chat_id, OFF, now_ms())  # chat bị chặn thì không tự đánh giá
                    reply = self.commands.handle(cmd, msg, role, members, self._self_identity()[0])
                if reply:
                    await self._send(msg.chat_id, reply, split=False)  # trả lời lệnh (danh sách, trợ giúp) đi một khối
            else:
                log.info("Bỏ qua lệnh /%s ở chat chưa được phép (%s)", cmd.name, msg.from_id)
            return

        if not self._chat_allowed(msg, is_owner):
            log.debug("Chat %s chưa được cho phép", msg.chat_id)
            if not self.settings.owner_zalo_id and not msg.is_group and msg.from_id not in self._hinted:
                # Chưa có chủ bot nên không ai được phép; nhắn hướng dẫn một lần thay vì im lặng.
                self._hinted.add(msg.from_id)
                await self._send(msg.chat_id, NO_OWNER_HINT.format(user_id=msg.from_id))
            return

        # Bộ lọc (có thể gọi AI) chạy trong hàng đợi của từng chat: không làm chậm chat khác, giữ đúng thứ tự tin.
        self._enqueue(Job(msg))

    async def _maybe_link(self, msg: IncomingMessage) -> bool:
        """Người dùng nhắn mã lấy trong web app: báo web liên kết Zalo này với Gmail của họ. Không tốn token."""
        from pylos.gate.main_gate.external_apps import server_client

        match = LINK_CODE.match(msg.text or "")
        if not match or not server_client.configured():
            return False
        result = await server_client.request("POST", "/zalo-link", timeout=20, json={
            "code": match.group(1), "zaloUid": msg.from_id, "zaloName": msg.from_name,
        })
        if isinstance(result, dict) and "error" in result:
            # Web trả lỗi kèm lời giải thích (mã sai, hết hạn, gửi sai quá nhiều lần); mất mạng thì báo thử lại sau.
            text = (result.get("message") or LINK_OFFLINE) if result.get("status") else LINK_OFFLINE
            log.info("Liên kết Zalo thất bại cho %s: %s", msg.from_id, result["error"])
        else:
            member = result.get("member") or {}
            who = " ".join(x for x in (member.get("name"), f"({member['email']})" if member.get("email") else "") if x)
            text = (f"✅ Đã liên kết Zalo này với tài khoản {who or 'của bạn'}. Từ giờ lịch được giao cho bạn trong nhóm "
                    "sẽ tự vào Google Lịch của bạn.")
            log.info("Đã liên kết Zalo %s với tài khoản trên web", msg.from_id)
        await self._send(msg.chat_id, text)
        return True

    def _is_owner(self, user_id: str) -> bool:
        return bool(self.settings.owner_zalo_id) and user_id == self.settings.owner_zalo_id

    def _role(self, msg: IncomingMessage, is_owner: bool | None = None) -> str:
        return role_of(
            is_owner=self._is_owner(msg.from_id) if is_owner is None else is_owner, groups=self.groups,
            chat_id=msg.chat_id, user_id=msg.from_id, is_group=msg.is_group, assign_allowed=self.settings.assign_allowed,
        )

    def _chat_allowed(self, msg: IncomingMessage, is_owner: bool) -> bool:
        if not msg.is_group and is_owner:
            return True  # chat riêng với chủ bot luôn được phép
        return self.groups.is_allowed(msg.chat_id, self.settings.allow_all_chats)

    def _over_budget(self) -> bool:
        budget = self.settings.daily_token_budget
        return budget > 0 and self.usage.used_today() >= budget

    def _self_identity(self) -> tuple[str, str]:
        """(id, tên) của acc bot; chỉ có khi chạy trên acc Zalo cá nhân."""
        return str(getattr(self.zalo, "self_id", "") or ""), str(getattr(self.zalo, "self_name", "") or "")

    # ---------- hàng đợi theo chat ----------

    def _enqueue(self, job: Job) -> None:
        chat_id = job.msg.chat_id
        queue = self._queues.get(chat_id)
        if queue is None:
            queue = self._queues[chat_id] = asyncio.Queue()
        worker = self._workers.get(chat_id)
        if worker is None or worker.done():
            self._workers[chat_id] = asyncio.create_task(self._worker(chat_id, queue), name=f"chat-{chat_id}")
        queue.put_nowait(job)

    async def _worker(self, chat_id: str, queue: asyncio.Queue[Job]) -> None:
        """Xử lý tuần tự các tin của một chat để câu trả lời không lẫn nhau."""
        trace_chat(chat_id)  # task này (và việc nền nó tạo) chỉ làm cho chat này
        while True:
            job = await queue.get()
            try:
                await self._process(job)
            except Exception:
                log.exception("Lỗi xử lý tin ở chat %s", chat_id)
            finally:
                queue.task_done()
            self._schedule_archive(chat_id)

    async def drain(self) -> None:
        """Chờ mọi hàng đợi và việc cất memorydata xử lý xong (dùng trong test và khi tắt)."""
        for queue in list(self._queues.values()):
            await queue.join()
        await asyncio.gather(*self._archive_tasks.values(), *self.reviewer.tasks.values(), return_exceptions=True)

    async def stop(self) -> None:
        tasks = [*self._workers.values(), *self._archive_tasks.values(), *self.reviewer.tasks.values()]
        for task in tasks:
            task.cancel()  # đang tóm tắt dở thì chưa ghi gì: lần chạy sau làm lại
        await asyncio.gather(*tasks, return_exceptions=True)
        self._workers.clear()
        self._archive_tasks.clear()
        self.reviewer.tasks.clear()

    # ---------- memorydata theo ngày ----------

    SUMMARY_RETRY_SECONDS = 600  # tóm tắt lỗi: thử lại ở tin sau, cách ít nhất từng này giây
    SUMMARY_MAX_FAILURES = 3  # lỗi từng này lần: cất file cũ, giữ tóm tắt trước đó

    def _schedule_archive(self, chat_id: str) -> None:
        """Túp lều còn memorydata của ngày cũ: tóm tắt + cất vào lost_memory ở nền, không bắt tin sau phải chờ."""
        running = self._archive_tasks.get(chat_id)
        if running is not None and not running.done():
            return
        if time.monotonic() < self._archive_failures.get(chat_id, (0, 0.0))[1]:
            return
        try:
            if not self.memory.old_files(chat_id):
                return
        except OSError as exc:
            log.warning("Không đọc được túp lều %s: %s", chat_id, exc)
            return
        self._archive_tasks[chat_id] = asyncio.create_task(self._archive_memory(chat_id), name=f"memory-{chat_id}")

    async def _archive_memory(self, chat_id: str) -> None:
        trace_message()  # việc nền, không thuộc tin nào
        try:
            plan = self.memory.archive_plan(chat_id)
            if plan is None:
                return
            words = self.settings.memory_summary_words
            summary = plan.previous if words > 0 else ""
            summarize = getattr(self.agent, "summarize", None)
            if words > 0 and plan.text and summarize is not None:
                try:
                    text, tokens = await summarize(plan.prompt(), words, model=self.settings.filter_model or None)
                except Exception as exc:  # noqa: BLE001 - lỗi tóm tắt không được làm mất dữ liệu: file cũ ở nguyên chỗ
                    count = self._archive_failures.get(chat_id, (0, 0.0))[0] + 1
                    if count < self.SUMMARY_MAX_FAILURES:
                        self._archive_failures[chat_id] = (count, time.monotonic() + self.SUMMARY_RETRY_SECONDS)
                        log.warning("Tóm tắt memorydata ngày cũ ở chat %s lỗi (lần %d), %d phút nữa thử lại: %s: %s",
                                    chat_id, count, self.SUMMARY_RETRY_SECONDS // 60, type(exc).__name__, str(exc)[:150])
                        return
                    log.warning("Tóm tắt memorydata ngày cũ ở chat %s lỗi %d lần: cất file cũ, giữ tóm tắt trước đó",
                                chat_id, count)
                else:
                    self.usage.add(tokens)  # tóm tắt cũng tốn token: tính vào hạn mức ngày
                    self.stats.incr("tokens", tokens)
                    summary = clip_words(text, words) or summary
            moved = self.memory.archive(chat_id, plan, summary or None)
            self._archive_failures.pop(chat_id, None)
            log.info("Chat %s: đã cất %d file memorydata ngày cũ vào lost_memory (%s)", chat_id, len(moved),
                     f"tóm tắt {len(summary.split())} từ" if summary else "không có tóm tắt")
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Lỗi khi cất memorydata ngày cũ ở chat %s", chat_id)
            self._archive_failures[chat_id] = (self._archive_failures.get(chat_id, (0, 0.0))[0],
                                               time.monotonic() + self.SUMMARY_RETRY_SECONDS)

    async def _process(self, job: Job) -> None:
        msg = job.msg
        trace_message(msg.message_id or str(msg.date_ms or ""), f"{msg.from_name}: {msg.text or '[' + msg.kind + ']'}")
        members = await self._members(msg.chat_id) if msg.is_group else {}
        decision = await self._decide(msg, members)
        bare_call = decision.passed and not decision.prompt
        # Đọc trước khi ghi tin mới: ngữ cảnh là các tin TRƯỚC tin đang xét.
        note = self._bare_call_note(msg.chat_id) if bare_call else ""
        self.memory.add_user(msg.chat_id, msg_id=msg.message_id, uid=msg.from_id, name=msg.from_name,
                             text=msg.text, is_text=msg.is_text, decision=decision.as_record(), kind=msg.kind,
                             to=addressees(msg, called_people(msg.text or "", self._people(msg.chat_id, members), msg.from_id)
                                           if msg.is_group else ()))
        if msg.is_group:
            self.stats.incr("filter_pass" if decision.passed else "filter_block")
        log.debug("Lọc tin chat=%s: %s (%s) %s", msg.chat_id, decision.passed, decision.stage, decision.reason)

        if not decision.passed:
            if not msg.is_text and not msg.is_group:
                await self._say(msg.chat_id, NON_TEXT_REPLY)
            return
        prompt = self._bare_call_prompt(msg) if bare_call else decision.prompt or ""
        if not self.user_limiter.allow(f"{msg.chat_id}:{msg.from_id}") or not self.chat_limiter.allow(msg.chat_id):
            log.warning("Vượt giới hạn tần suất: chat=%s user=%s", msg.chat_id, msg.from_id)
            return
        media: MediaFile | None = None
        if msg.has_media:
            if not self.media_limiter.allow(f"{msg.chat_id}:{msg.from_id}"):
                log.warning("Vượt giới hạn số tệp mỗi giờ: chat=%s user=%s", msg.chat_id, msg.from_id)
                return
            media = await self._fetch_media(msg)
            if media is None:
                return
        elif msg.has_document and self.settings.doc_tools:
            if not self.media_limiter.allow(f"{msg.chat_id}:{msg.from_id}"):
                log.warning("Vượt giới hạn số tệp mỗi giờ: chat=%s user=%s", msg.chat_id, msg.from_id)
                return
            saved = await self._fetch_document(msg)
            if saved is None:
                return
            prompt = f"{prompt}\n[Tệp đã nhận: {saved.name}]"
        if msg.is_group and not bare_call:
            note = self._scene_note(msg, members)
        await self._reply(msg, prompt, decision, media, note=note)

    def _people(self, chat_id: str, members: dict[str, str]) -> dict[str, str]:
        """{uid: tên} mọi người trong nhóm bot biết, không gồm chính bot."""
        names = {**members, **people_in(self.memory.recent(chat_id, CONVERSATION_LINES))}
        names.pop(self._self_identity()[0], None)
        return names

    def _scene_note(self, msg: IncomingMessage, members: dict[str, str]) -> str:
        """Tin đang được quote và chuyện trong nhóm mà session không có (các tin không gửi cho bot), chỉ dùng cho lượt này."""
        lines = []
        self_id = self._self_identity()[0]
        if msg.quote is not None:
            who = "chính bạn" if msg.quote.owner_id == self_id else msg.quote.name or "người khác"
            lines.append(f"{msg.from_name} đang trả lời tin của {who}: "
                         f"\"{msg.quote.text[:QUOTE_CHARS] or '(tin không có chữ, bạn không xem được)'}\"")
        count = self.settings.filter_context_lines
        records = self.memory.recent(msg.chat_id, count + 1)[:-1] if count else []  # dòng cuối là chính tin này
        if any(r.get("role") == "user" and not (r.get("filter") or {}).get("passed") for r in records):
            lines.append(f"{SCENE_TEXT}\n{transcript(records, self._people(msg.chat_id, members), self_id)}")
        if not lines:
            return ""
        return f"[Ghi chú của hệ thống: bạn đang trả lời {msg.from_name}.\n" + "\n".join(lines) + "]"

    def _bare_call_prompt(self, msg: IncomingMessage) -> str:
        """Nội dung cho tin chỉ @tag hoặc gõ từ gọi bot: kèm tin đang được trả lời, nếu có."""
        quote = msg.quote
        if quote is None:
            return BARE_CALL_TEXT
        who = "chính bạn" if quote.owner_id == self._self_identity()[0] else quote.name
        text = quote.text[:QUOTE_CHARS] or "(tin không có chữ, bạn không xem được)"
        return f"{BARE_CALL_TEXT}\n[Đang trả lời tin của {who}: {text}]"

    def _message_text(self, msg: IncomingMessage) -> str | None:
        """Chữ mà lượt này được phép ghi nhớ từ đó: tin đang trả lời và tin người khác mà nó quote."""
        if msg.has_media:
            return None
        quoted = msg.quote.text if msg.quote is not None and msg.quote.owner_id != self._self_identity()[0] else ""
        return f"{msg.text or ''}\n{quoted}"

    def _bare_call_note(self, chat_id: str) -> str:
        """Lời dặn và các tin gần đây, chỉ gửi cho AI ở lượt này (không ghi vào session)."""
        records = self.memory.recent(chat_id, self.settings.filter_context_lines)
        names = people_in(records, self._self_identity()[0])
        lines = [memory_line(r, limit=300, names=names) for r in records]
        return BARE_CALL_NOTE + ("\nCác tin gần đây:\n" + "\n".join(lines) if lines else "")

    DOC_UNSUPPORTED_REPLY = "Mình chỉ đọc được tệp .docx, .md và .txt thôi."

    async def _fetch_document(self, msg: IncomingMessage) -> Any:
        """Tải tệp tài liệu của tin đã qua lọc vào huts/<chat>/docs/. Lỗi: báo ngắn ở chat riêng rồi trả None."""
        att = msg.document_attachment
        folder = doc_files.docs_dir(self.settings.huts_dir, msg.chat_id)
        max_bytes = self.settings.doc_max_mb * 1024 * 1024
        result = await fetch_document(att, folder, max_bytes) if att is not None else MediaError("unsupported")
        if isinstance(result, MediaError):
            log.warning("Không lấy được tệp tài liệu ở chat %s: %s %s", msg.chat_id, result.reason, result.detail)
            if not msg.is_group:
                if result.reason == "too_large":
                    await self._say(msg.chat_id, MEDIA_TOO_LARGE_REPLY.format(mb=self.settings.doc_max_mb))
                else:
                    await self._say(msg.chat_id, self.DOC_UNSUPPORTED_REPLY if result.reason == "unsupported"
                                    else MEDIA_FAILED_REPLY)
            return None
        try:
            doc_files.prune(folder, self.settings.doc_keep_days)
        except OSError as exc:
            log.warning("Không dọn được thư mục tài liệu: %s", exc)
        return result

    async def _fetch_media(self, msg: IncomingMessage) -> MediaFile | None:
        """Tải tệp của tin đã qua lọc vào túp lều. Lỗi: báo ngắn ở chat riêng (nhóm im lặng) rồi trả None."""
        settings = self.settings
        limits = Limits(settings.media_max_mb_photo, settings.media_max_mb_audio, settings.media_max_mb_video)
        att = msg.attachments[0]
        name = (msg.message_id or f"{msg.date_ms or now_ms()}").replace("/", "_")
        result = await fetch_attachment(att, self.media.dir_for(msg.chat_id), name, limits)
        if isinstance(result, MediaError):
            log.warning("Không lấy được tệp %s ở chat %s: %s %s", att.kind, msg.chat_id, result.reason, result.detail)
            if not msg.is_group:
                if result.reason == "too_large":
                    mb = int(limits.max_bytes(att.kind) / 1024 / 1024)
                    await self._say(msg.chat_id, MEDIA_TOO_LARGE_REPLY.format(mb=mb))
                else:
                    await self._say(msg.chat_id, MEDIA_UNSUPPORTED_REPLY if result.reason == "unsupported"
                                    else MEDIA_FAILED_REPLY)
            return None
        self.media.save(msg.chat_id, name, result, uid=msg.from_id, caption=msg.text or "")
        return result

    GROUNDING_COOLDOWN = 3600  # Gemini báo hết hạn mức Google Search (429): nghỉ 1 giờ rồi mới thử lại

    def _web_search(self, brain: Any = None, tavily_key: str = "", spend: Any = None) -> Any:
        """Hàm tìm web cho tool tim_web (ToolContext.web_search); None nếu không có nguồn tìm nào hoặc đang tắt.

        Nguồn (WEB_SEARCH_PROVIDER): gemini = Google Search của Gemini; tavily = Tavily (TAVILY_API_KEY);
        brave = Brave Search API (BRAVE_API_KEY); auto = Gemini trước, Gemini lỗi hoặc hết hạn mức (429) thì lần lượt
        Tavily rồi Brave (nguồn nào có khoá), và nghỉ Gemini 1 giờ sau lỗi 429.

        Agent trong nhóm có khoá riêng: `brain` (Gemini của nó) và `tavily_key` được dùng trước, không tính vào số lượt tìm chung
        và không bị ảnh hưởng khi nguồn chung hết hạn mức. `spend(token)`: nơi cộng token, mặc định là hạn mức chung."""
        settings = self.settings
        if not settings.web_tools or not settings.web_search:
            return None
        provider = settings.web_search_provider
        owner = self if brain is None else brain  # ai giữ mốc "Google Search hết hạn mức"
        gemini = getattr(brain or self.agent, "search", None) if provider in ("auto", "gemini") else None
        own = [("Tavily", web_reader.tavily_search, tavily_key)] if tavily_key and provider in ("auto", "tavily") else []
        backups = own + [(name, func, key) for name, func, key in (
            ("Tavily", web_reader.tavily_search, settings.tavily_api_key),
            ("Brave Search", web_reader.brave_search, settings.brave_api_key),
        ) if key and provider in ("auto", name.split()[0].lower())]
        if gemini is None and not backups:
            return None

        async def run(query: str) -> dict[str, Any]:
            limit = self.settings.web_search_per_day
            full = limit > 0 and self.web_searches.today() >= limit
            if full and brain is None and not own:
                return {"error": "Hôm nay đã dùng hết lượt tìm web, mai thử lại nhé."}
            problems = []
            if full and brain is None:
                problems.append("đã dùng hết lượt tìm web chung hôm nay")
            elif gemini is not None and time.monotonic() >= getattr(owner, "_grounding_off_until", 0.0):
                try:
                    result, tokens = await gemini(query)
                except Exception as exc:  # noqa: BLE001 - lỗi tìm kiếm báo cho model, không làm sập lượt trả lời
                    if getattr(exc, "code", None) == 429:
                        owner._grounding_off_until = time.monotonic() + self.GROUNDING_COOLDOWN
                        log.warning("Gemini Google Search hết hạn mức (429): nghỉ %d phút%s", self.GROUNDING_COOLDOWN // 60,
                                    ", dùng " + "/".join(b[0] for b in backups) if backups
                                    else "; thêm TAVILY_API_KEY để có nguồn tìm dự phòng")
                        problems.append("Google Search của Gemini hết hạn mức")
                    else:
                        log.warning("Gemini Google Search lỗi: %s: %s", type(exc).__name__, str(exc)[:150])
                        problems.append("Google Search của Gemini đang lỗi")
                else:
                    if brain is None:
                        self.web_searches.incr()
                    if spend is not None:
                        spend(tokens)
                    else:
                        self.usage.add(tokens)  # tìm web cũng tốn token: tính vào hạn mức ngày
                        self.stats.incr("tokens", tokens)
                    return result
            elif gemini is not None:
                problems.append("Google Search của Gemini đang tạm nghỉ do hết hạn mức")
            for index, (name, func, key) in enumerate(backups):
                private = index < len(own)
                if full and not private:
                    break
                try:
                    result = await func(query, key)
                except web_reader.SearchError as exc:
                    log.warning("%s lỗi: %s", name, exc)
                    problems.append(str(exc))
                else:
                    if not private:
                        self.web_searches.incr()
                    return result
            return {"error": "Chưa tìm web được (" + "; ".join(problems or ["không có nguồn tìm"]) + "). "
                             "Hãy nói thật với người dùng là chưa tìm được; nếu họ có link thì nhờ gửi link để đọc."}

        return run

    def _video_reader(self) -> Any:
        """Hàm cho Gemini xem video YouTube (ToolContext.video_reader); None nếu agent không xem được hoặc tool web tắt."""
        watch = getattr(self.agent, "watch_video", None)
        if watch is None or not self.settings.web_tools:
            return None

        async def run(url: str, question: str) -> dict[str, Any]:
            try:
                result, tokens = await watch(url, question)
            except Exception as exc:  # noqa: BLE001 - video riêng tư, quá dài, hết hạn mức...
                log.warning("Xem video %s lỗi: %s: %s", url, type(exc).__name__, str(exc)[:150])
                return {"error": "Không xem được video (có thể video riêng tư, bị giới hạn tuổi hoặc quá dài)."}
            self.usage.add(tokens)
            self.stats.incr("tokens", tokens)
            return result

        return run

    def _turns(self, chat_id: str, records: list[dict[str, Any]]) -> list[Turn]:
        """Lịch sử thành Turn. Tệp của vài lượt gần nhất (còn hạn, còn trên đĩa) được đính kèm lại để hỏi tiếp được."""
        settings = self.settings
        user_rows = [i for i, r in enumerate(records) if r.get("role", "user") == "user"]
        recent_rows = set(user_rows[-settings.media_followup_turns:]) if settings.media_followup_turns > 0 else set()
        max_age = settings.media_followup_minutes * 60
        cutoff_ms = now_ms() - settings.media_followup_minutes * 60_000
        turns = []
        for i, r in enumerate(records):
            text, refs = str(r.get("text", "")), ()
            ids = [str(m) for m in r.get("media") or []]
            if ids:
                if i in recent_rows and int(r.get("t") or 0) >= cutoff_ms:
                    found = self.media.recent(chat_id, ids, max_age)
                    refs = tuple(MediaRef(row["full_path"], row["mime"], row["kind"], row["msg_id"],
                                          row.get("file_uri", ""), float(row.get("file_uri_expires") or 0))
                                 for row in found)
                if not refs:
                    text = f"[tệp đính kèm đã hết hạn lưu] {text}"
            turns.append(Turn(r.get("role", "user"), text, str(r.get("name", "")), refs))
        return turns

    def _save_file_uris(self, chat_id: str, turns: list[Turn]) -> None:
        """Lưu file_uri vừa tải lên Files API để lần hỏi tiếp không tải lại."""
        for turn in turns:
            for ref in turn.media:
                if ref.file_uri and ref.msg_id:
                    self.media.set_file_uri(chat_id, ref.msg_id, ref.file_uri, ref.file_uri_expires)

    def _shift_allowed(self, chat_id: str) -> bool:
        """Bot lọc được đổi model cho chat này: MODEL_SHIFT bật và chat không đặt /model fixed."""
        return self.settings.model_shift and self.groups.get(chat_id).model_mode != MODEL_FIXED

    def _model_for(self, msg: IncomingMessage, decision: Decision) -> dict[str, Any]:
        """Model, thinking và dự phòng cho lượt trả lời này (rỗng = dùng cấu hình chung).

        Chat giữ hồ sơ bot lọc chọn lần gần nhất cho tới khi bot lọc đổi. Mỗi lần đổi ghi log INFO: hồ sơ, model và
        thinking từ -> sang (chỉ phần thật sự đổi), tầng lọc và lý do. Phân loại lỗi hoặc /model fixed thì giữ nguyên."""
        chat_id = msg.chat_id
        held = self.active_models.get(chat_id)
        profile = decision.profile
        if profile and self._shift_allowed(chat_id) and profile != held.get("profile"):
            chosen: Profile = self.instructions.profiles()[profile]
            now_model = held.get("model") or self.settings.gemini_model
            now_thinking = held.get("thinking") or self.settings.thinking_level
            parts = [f"hồ sơ {held.get('profile') or 'chưa có'} -> {profile}"]
            if chosen.model != now_model:
                parts.append(f"model {now_model} -> {chosen.model}")
            if chosen.thinking != now_thinking:
                parts.append(f"thinking {now_thinking} -> {chosen.thinking}")
            log.info("Chuyển model ở chat %s: %s (tầng lọc=%s, lý do=%s)", chat_id, ", ".join(parts), decision.stage,
                     decision.reason)
            self.active_models.set(chat_id, profile=profile, model=chosen.model, thinking=chosen.thinking,
                                   fallbacks=chosen.fallbacks)
            held = self.active_models.get(chat_id)
        if not held:
            return {}
        return {"model": held["model"], "thinking_level": held["thinking"], "fallbacks": tuple(held["fallbacks"])}

    async def _decide(self, msg: IncomingMessage, members: dict[str, str] | None = None) -> Decision:
        try:
            decision = await self.filter.decide(
                msg,
                mode=self.groups.get(msg.chat_id).mode if msg.is_group else "",
                over_budget=self._over_budget(),
                # Đọc trước khi ghi tin mới: ngữ cảnh là các tin TRƯỚC tin đang xét.
                # Nhiều hơn số dòng đưa cho AI: luật "ai đang nói với ai" cần nhìn xa hơn.
                recent=self.memory.recent(msg.chat_id, max(CONVERSATION_LINES, self.settings.filter_context_lines)),
                current_profile=self.active_models.get(msg.chat_id).get("profile", ""),
                shift=self._shift_allowed(msg.chat_id),
                members=members,
            )
        except Exception as exc:  # noqa: BLE001 - lỗi bộ lọc: ghi lại, coi như không gọi bot
            log.exception("Bộ lọc lỗi ở chat %s", msg.chat_id)
            return Decision(False, "error", f"bộ lọc lỗi: {type(exc).__name__}")
        if decision.tokens:
            self.usage.add(decision.tokens)
            self.stats.incr("tokens", decision.tokens)
        return decision

    async def _members(self, chat_id: str) -> dict[str, str]:
        """{uid: tên} thành viên nhóm để bot tag được (chỉ acc Zalo cá nhân có danh sách này)."""
        lookup = getattr(self.zalo, "members", None)
        if lookup is None:
            return {}
        try:
            return await asyncio.to_thread(lookup, chat_id)
        except Exception:  # noqa: BLE001 - thiếu danh sách thì bot vẫn trả lời, chỉ không tag được
            log.exception("Không lấy được thành viên nhóm %s", chat_id)
            return {}

    async def _say(self, chat_id: str, text: str, to: str = "") -> None:
        """Gửi và ghi vào memorydata (không vào session). `to`: uid người đang được trả lời."""
        self.memory.add_model(chat_id, text, to)
        await self._send(chat_id, text)

    async def _reply(self, msg: IncomingMessage, prompt: str, decision: Decision | None = None,
                     media: MediaFile | None = None, note: str = "") -> None:
        """`note`: lời dặn thêm cho AI ở riêng lượt này, không ghi vào session."""
        try:
            await self.zalo.send_chat_action(msg.chat_id, "typing")
        except Exception as exc:  # noqa: BLE001 - chỉ là hiệu ứng "đang gõ"
            log.debug("sendChatAction lỗi: %s", exc)

        media_ids = [media.path.stem] if media is not None else None
        self.history.append(msg.chat_id, "user", prompt, uid=msg.from_id, name=msg.from_name, media=media_ids)
        records = self.history.recent(msg.chat_id, self.settings.history_turns)
        turns = self._turns(msg.chat_id, records)
        if "ghi_khai_niem" in self.tool_names and self.settings.long_term_memory:
            last_reply = next((str(r.get("text", "")) for r in reversed(records[:-1]) if r.get("role") == "model"), "")
            if looks_like_teaching(prompt, last_reply):
                note = f"{note}\n\n{TEACHING_NOTE}".strip()
        if note:
            turns[-1] = dataclasses.replace(turns[-1], text=f"{turns[-1].text}\n\n{note}")
        members = await self._members(msg.chat_id) if msg.is_group else {}
        is_owner = self._is_owner(msg.from_id)
        role = self._role(msg, is_owner)
        self_id, _ = self._self_identity()
        colleagues = self.room.colleagues(MAIN_ID) if self.room is not None else []

        async def call_agent(target: str, request: str) -> dict[str, Any]:
            return await self.room.ask(MAIN_ID, target, request)

        ctx = ToolContext(
            msg.chat_id, msg.from_id, msg.from_name, is_owner, self.settings.data_dir, self.settings.huts_dir,
            is_group=msg.is_group, chat_name=self._chat_name(msg), message_id=msg.message_id,
            message_text=self._message_text(msg),
            mentions=tuple(m for m in msg.mentions if m != self_id), members=members, self_id=self_id,
            can_assign=role in (LEADER, OWNER), role=role, web_search=self._web_search(),
            video_reader=self._video_reader(), call_agent=call_agent if colleagues else None,
            teams=({k: list(t["members"]) for k, t in self.groups.get(msg.chat_id).teams.items()} if msg.is_group else {}),
        )
        team_names = [t["name"] for t in self.groups.get(msg.chat_id).teams.values()] if msg.is_group else []
        long_term = []
        if decision is not None and decision.memory and self.settings.long_term_memory:
            long_term = self.long_memory.read(msg.chat_id, decision.memory, self.settings.long_term_memory_chars)
        system = self.prompts.build(is_group=msg.is_group, tool_names=self.tool_names, members=list(members.values()),
                                    sender_role=role, team_names=team_names, long_term=long_term,
                                    colleagues=[(a.name, a.role) for a in colleagues])

        was_over = self._over_budget()
        overrides = self._model_for(msg, decision) if decision is not None else {}
        try:
            reply = await self.agent.reply(system, turns, ctx, **overrides)
            if FAKE_NOTE.search(reply.text or "") and not ctx.outbox:
                # model viết "(đã gửi ...)" mà chưa gọi tool nào (bắt chước ghi chú lịch sử): nhắc một lần rồi cho làm lại
                log.warning("Chat %s: model nói đã gửi tệp/ảnh nhưng không gọi tool, thử lại một lần", msg.chat_id)
                again = await self.agent.reply(system, [*turns, Turn("model", reply.text), Turn("user", RETRY_NUDGE)],
                                               ctx, **overrides)
                reply = dataclasses.replace(again, tokens=again.tokens + reply.tokens)
            self._save_file_uris(msg.chat_id, turns)
        except Exception:
            log.exception("Agent lỗi ở chat %s", msg.chat_id)
            self.stats.incr("errors")
            await self._say(msg.chat_id, ERROR_REPLY, to=msg.from_id)
            return
        self.usage.add(reply.tokens)
        self.stats.incr("tokens", reply.tokens)
        self.stats.incr("replied")
        images = [o for o in ctx.outbox if isinstance(o, OutgoingImage)]
        documents_out = [o for o in ctx.outbox if isinstance(o, OutgoingFile)]
        self.stats.incr("images", len(images))
        self._record_model(msg, reply, overrides)
        names = {msg.from_name, *(t.name for t in turns), *self.filter.names()}
        text = strip_name_prefix(to_plain_text(reply.text), names)
        faked = bool(FAKE_NOTE.search(text)) and not images and not documents_out
        text = strip_fake_notes(text)
        if faked:  # model nói đã gửi tệp nhưng không gọi tool: báo thật thay vì để người dùng chờ tệp không bao giờ tới
            text = (text + "\n\n" + FILE_NOT_MADE).strip()
        if members:
            text = add_tags(text, prompt, members)  # model hay quên "@" trước tên người cần tag
        sent_images = await self._send_images(msg.chat_id, images)
        sent_files = await self._send_files(msg.chat_id, documents_out)
        notes = (f"\n(đã gửi {sent_images} ảnh)" if sent_images else "") + \
                (f"\n(đã gửi tệp: {', '.join(sent_files)})" if sent_files else "")
        self.history.append(msg.chat_id, "model", text + notes)
        await self._say(msg.chat_id, text, to=msg.from_id)

        if msg.is_group and not was_over and self._over_budget():
            log.warning("Đã vượt hạn mức token ngày: %d", self.usage.used_today())
            if self.groups.get(msg.chat_id).mode == MODE_ALL and self.usage.mark_notified(msg.chat_id):
                await self._say(msg.chat_id, BUDGET_NOTICE)

    def _record_model(self, msg: IncomingMessage, reply: Any, overrides: dict[str, Any]) -> None:
        """Ghi model vừa trả lời vào bot_status.txt cho trang Tổng quan; log khi phải dùng model dự phòng."""
        wanted = overrides.get("model") or self.settings.gemini_model
        used = getattr(reply, "model", "") or wanted
        if used != wanted:
            log.warning("Chat %s: model %s lỗi hoặc đang tạm nghỉ nên đã trả lời bằng model dự phòng %s", msg.chat_id, wanted, used)
        held = self.active_models.get(msg.chat_id)
        self.state.update(last_model=used, last_wanted_model=wanted, last_thinking=getattr(reply, "thinking", ""),
                          last_profile=held.get("profile", ""), last_chat=msg.chat_id, last_reply_at=now_ms())

    # ---------- gửi tin ----------

    async def _send(self, chat_id: str, text: str, split: bool = True) -> None:
        s = self.settings
        parts = split_reply(text, s.reply_split, s.reply_max_parts) if split else split_message(text)
        async with self._send_locks.setdefault(chat_id, asyncio.Lock()):
            for index, part in enumerate(parts):
                if index:
                    await self._pause_between_parts(chat_id)
                if not await self._send_chunk(chat_id, part):
                    rest = parts[index + 1:]
                    if rest:  # mảnh trước lỗi thì không gửi tiếp (sẽ lệch thứ tự), lưu phần còn lại để gửi lại
                        self.failed.add(chat_id, "\n".join(rest),"bỏ dở vì mảnh trước gửi lỗi")
                    return

    async def _pause_between_parts(self, chat_id: str) -> None:
        try:
            await self.zalo.send_chat_action(chat_id, "typing")
        except Exception as exc:  # noqa: BLE001 - chỉ là hiệu ứng "đang gõ"
            log.debug("sendChatAction lỗi: %s", exc)
        await asyncio.sleep(self.settings.reply_part_delay_ms / 1000)

    IMAGE_UNSUPPORTED = "Mình đã tạo ảnh nhưng chế độ Zalo này chưa gửi được ảnh."
    IMAGE_FAILED = "Mình đã tạo ảnh nhưng gửi vào chat bị lỗi, bạn nhờ lại sau nhé."

    async def _send_images(self, chat_id: str, images: list[OutgoingImage]) -> int:
        """Gửi các ảnh tool tao_anh vừa tạo, trước phần chữ của câu trả lời. Trả về số ảnh đã gửi được.

        Thử lại như tin chữ; gửi lỗi hẳn thì lưu vào failed.txt và báo người dùng một câu (không gửi tiếp ảnh sau)."""
        sent = 0
        failure: Exception | None = None
        async with self._send_locks.setdefault(chat_id, asyncio.Lock()):
            for image in images:
                failure = await self._send_image(chat_id, image)
                if failure is not None:
                    self.failed.add(chat_id, f"(ảnh) {image.path.name}", str(failure))
                    self.stats.incr("errors")
                    break
                sent += 1
        if failure is not None:
            await self._say(chat_id, self.IMAGE_UNSUPPORTED if isinstance(failure, ZaloUnsupported) else self.IMAGE_FAILED)
        return sent

    async def _send_image(self, chat_id: str, image: OutgoingImage) -> Exception | None:
        return await self._retry_send(getattr(self.zalo, "send_image", None), "ảnh", chat_id, image.path, image.caption)

    async def _retry_send(self, send: Any, label: str, chat_id: str, *args: Any) -> Exception | None:
        """Gọi send(chat_id, *args) với thử lại. None = xong; ngược lại là lỗi cuối (ZaloUnsupported: không thử lại)."""
        if send is None:
            return ZaloUnsupported(f"Zalo chưa có gửi {label}")
        delay, last = self.retry_delay, None
        for attempt in range(1, self.send_retries + 1):
            try:
                await send(chat_id, *args)
                return None
            except ZaloUnsupported as exc:
                return exc
            except ZaloError as exc:
                last = exc
                log.warning("Gửi %s lỗi (lần %d/%d) chat=%s: %s", label, attempt, self.send_retries, chat_id, exc)
            if attempt < self.send_retries:
                await asyncio.sleep(delay)
                delay *= 2
        return last

    FILE_AS_TEXT = "Mình chưa gửi được tệp {name} lên Zalo, nên gửi nội dung dưới dạng tin nhắn (tệp vẫn được giữ lại, bạn nhờ sửa tiếp được):"
    FILE_FAILED = "Mình đã làm xong tệp {name} nhưng gửi vào chat bị lỗi, bạn nhờ lại sau nhé."
    FILE_TEXT_MAX = 6000

    async def _send_files(self, chat_id: str, outgoing: list[OutgoingFile]) -> list[str]:
        """Gửi tệp tài liệu tool vừa tạo / sửa. Zalo chưa gửi được tệp (ZaloUnsupported) thì gửi nội dung dạng tin nhắn.
        Trả về tên các tệp đã tới tay người dùng (dạng tệp hoặc dạng chữ)."""
        done: list[str] = []
        seen: set = set()
        for item in outgoing:
            if item.path in seen:  # model gọi sửa nhiều lần cùng một tệp: gửi một lần
                continue
            seen.add(item.path)
            async with self._send_locks.setdefault(chat_id, asyncio.Lock()):
                failure = await self._retry_send(getattr(self.zalo, "send_file", None), "tệp", chat_id, item.path, item.caption)
            if failure is None:
                done.append(item.path.name)
                continue
            if isinstance(failure, ZaloUnsupported):
                if await self._send_file_as_text(chat_id, item):
                    done.append(item.path.name)
                continue
            self.failed.add(chat_id, f"(tệp) {item.path.name}", str(failure))
            self.stats.incr("errors")
            await self._say(chat_id, self.FILE_FAILED.format(name=item.path.name))
        return done

    async def _send_file_as_text(self, chat_id: str, item: OutgoingFile) -> bool:
        try:
            text = doc_reader.read_text(item.path)
        except (DocError, OSError) as exc:
            log.warning("Không đọc được tệp %s để gửi dạng chữ: %s", item.path, exc)
            await self._say(chat_id, self.FILE_FAILED.format(name=item.path.name))
            return False
        cut = len(text) > self.FILE_TEXT_MAX
        body = text[:self.FILE_TEXT_MAX] + ("\n…(còn nữa, tệp dài quá nên mình chỉ gửi phần đầu)" if cut else "")
        head = (item.caption + "\n" if item.caption else "") + self.FILE_AS_TEXT.format(name=item.path.name)
        await self._send(chat_id, f"{head}\n\n{body}", split=False)
        return True

    async def _send_chunk(self, chat_id: str, text: str) -> bool:
        delay = self.retry_delay
        last_error = ""
        for attempt in range(1, self.send_retries + 1):
            try:
                await self.zalo.send_message(chat_id, text)
                return True
            except ZaloError as exc:
                last_error = str(exc)
                log.warning("Gửi tin lỗi (lần %d/%d) chat=%s: %s", attempt, self.send_retries, chat_id, exc)
            if attempt < self.send_retries:
                await asyncio.sleep(delay)
                delay *= 2
        self.failed.add(chat_id, text, last_error)
        self.stats.incr("errors")
        log.error("Bỏ cuộc gửi tin tới chat %s, đã lưu vào failed.txt", chat_id)
        return False


RETRY_NUDGE = ("[Hệ thống] Bạn vừa viết \"(đã gửi ...)\" nhưng chưa gọi tool nào nên chưa có tệp hay ảnh nào được gửi. "
               "Dòng đó do hệ thống tự thêm, bạn đừng tự viết. Hãy gọi đúng tool (tao_tai_lieu, sua_tai_lieu hoặc tao_anh) "
               "rồi trả lời ngắn gọn.")
FILE_NOT_MADE ="Mình chưa tạo được tệp lần này, bạn nhờ lại giúp mình nhé."
FAKE_NOTE = re.compile(r"^[ \t]*\((?:đã gửi tệp:[^)\n]*|đã gửi \d+ ảnh)\)[ \t]*$", re.IGNORECASE | re.MULTILINE)


def strip_fake_notes(text: str) -> str:
    """Bỏ dòng "(đã gửi tệp: ...)" do model tự viết bắt chước ghi chú lịch sử (ghi chú thật do code thêm, không gửi đi)."""
    return FAKE_NOTE.sub("", text).strip()


def strip_name_prefix(text: str, names: set[str]) -> str:
    """Model hay bắt chước dạng "Tên: nội dung" của lịch sử và trả "An: ...": bỏ phần "Tên:" ở đầu."""
    for name in sorted((n.strip() for n in names if n and n.strip()), key=len, reverse=True):
        match = re.match(rf"\s*{re.escape(name)}\s*:\s*", text, re.IGNORECASE)
        if match and text[match.end():].strip():
            return text[match.end():]
    return text
