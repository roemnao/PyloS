"""Đọc cấu hình từ biến môi trường / file .env."""

from __future__ import annotations

import re

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

from pylos.lobby.dispatch.shared.userdata_paths import AGENT_KEYS_REL, APP_HOME, APP_NAME, DATA_REL, ENV_FILE, ENV_REL, FILTER_WORKSPACE_REL, HUTS_REL, PROJECTS_REL, LOGS_REL, RESIDENTS_REL, SESSION_REL, SYSTEM_FILE_REL, SYSTEM_REL, WORKSPACE_REL, app_home, is_frozen

# Giữ tên PROJECT_ROOT cho code cũ; khi chạy từ exe nó là thư mục chứa exe.
PROJECT_ROOT = APP_HOME

# Các biến được nạp từ .env (không phải biến môi trường thật). Khi bật tiến trình con,
# gateway bỏ chúng đi để tiến trình con đọc .env mới nhất thay vì thừa hưởng giá trị cũ.
LOADED_FROM_DOTENV: set[str] = set()


# Trang quản lý bot trên VPS (REMOTE_URL để trống thì dùng địa chỉ này; đặt "off" để tắt hẳn).
DEFAULT_REMOTE_URL = "https://unousgrowth.com"


WEB_SEARCH_PROVIDERS = ("auto", "gemini", "tavily", "brave")


class ConfigError(Exception):
    """Cấu hình thiếu hoặc sai; thông báo đã sẵn sàng để in cho người dùng."""


def _csv(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def _int(env: dict[str, str], name: str, default: int, minimum: int = 0) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} phải là số nguyên, đang là {raw!r}") from exc
    if value < minimum:
        raise ConfigError(f"{name} phải >= {minimum}, đang là {value}")
    return value


def _bool(env: dict[str, str], name: str, default: bool) -> bool:
    raw = env.get(name, "").strip().lower()
    if not raw:
        return default
    if raw in ("1", "true", "yes", "on", "có"):
        return True
    if raw in ("0", "false", "no", "off", "không"):
        return False
    raise ConfigError(f"{name} phải là true hoặc false, đang là {raw!r}")


THINKING_LEVELS = ("low", "medium", "high")
SHIFT_PROFILES = ("routine", "reflective", "coding", "documents")  # khớp SOUL.md


@dataclass(frozen=True)
class Settings:
    zalo_bot_token: str
    gemini_api_key: str
    gemini_model: str
    owner_zalo_id: str
    allowed_chat_ids: tuple[str, ...]
    bot_triggers: tuple[str, ...]
    receive_mode: str
    webhook_secret: str
    webhook_host: str
    webhook_port: int
    data_dir: Path
    workspace_dir: Path
    log_dir: Path
    log_level: str
    history_turns: int
    max_tool_rounds: int
    max_output_tokens: int
    llm_timeout_seconds: int
    user_rate_per_min: int
    chat_rate_per_min: int
    daily_token_budget: int
    # Mức "suy nghĩ" của Gemini khi trả lời: low (nhanh, rẻ) | medium | high (kỹ nhưng chậm, dễ hết giờ)
    thinking_level: str = "low"
    # Bot lọc được đổi model + thinking theo loại việc (hồ sơ và model dự phòng riêng: căn hộ bot lọc, SOUL.md).
    model_shift: bool = True
    # Model dự phòng chung, thử lần lượt khi model đang dùng quá tải (503), hết hạn mức (429), không tồn tại (404) hoặc hết giờ
    fallback_models: tuple[str, ...] = ("gemini-3.5-flash-lite",)
    # Model vừa lỗi bị tạm nghỉ (không được thử lại) trong chừng này phút, tính từ lúc lỗi. 0 = không tạm nghỉ
    model_retry_minutes: int = 5
    admin_token: str = ""
    admin_port: int = 8081
    admin_show_history: bool = True
    gemini_trace: bool = True  # ghi lại lời gửi cho Gemini vào túp lều (trang "Phiên Gemini")
    trace_days: int = 3  # số ngày giữ trace; 0 = giữ hết
    long_term_memory: bool = True  # huts/<chat>/long_term_memory/: file trí nhớ (glossary...), bộ lọc chọn file cần đọc
    long_term_memory_chars: int = 6000  # mỗi file trí nhớ đưa vào prompt tối đa từng này ký tự (mục mới nhất); 0 = hết
    allow_all_chats: bool = False
    # RECEIVE_MODE=personal: chạy trên acc Zalo cá nhân thay cho Zalo Bot (xem gate/main_gate/zalo/personal_account.py)
    zalo_imei: str = ""
    # Tên gọi bot: tin trong nhóm nhắc tới một trong các tên này (hoặc @tag acc bot) thì bot trả lời, không cần /bot
    bot_names: tuple[str, ...] = ("bot",)
    # Bộ lọc tin nhóm (bot/core/message_filter.py) và memorydata (mọi tin của từng hội thoại)
    filter_ai: bool = True
    filter_model: str = ""
    # Căn hộ của bot lọc: mọi .md/.txt trong đây là chỉ dẫn cho bộ lọc AI (thiếu thì dùng chỉ dẫn mặc định trong code)
    filter_workspace_dir: Path = Path(FILTER_WORKSPACE_REL)
    # Nơi có căn hộ của các agent khác: <residents_dir>/<id>/workspace/SOUL.md
    residents_dir: Path = Path(RESIDENTS_REL)
    # Khoá API riêng của từng agent (trang Agent ghi, bot đọc lại khi file đổi nên không cần khởi động lại)
    agent_keys_file: Path = Path(AGENT_KEYS_REL)
    filter_context_lines: int = 15
    memorydata_keep: int = 5000
    evaluate_messages: int = 50  # /evaluate: số tin gần nhất bot đọc lại
    # Sang ngày mới: memorydata ngày cũ được tóm tắt trong tối đa N từ, đặt ở đầu file hôm nay, file cũ vào lost_memory/. 0 = không tóm tắt
    memory_summary_words: int = 300
    # Ảnh, video, tin thoại: bot tải về túp lều rồi cho Gemini xem/nghe (xem gate/main_gate/media)
    media_input: bool = True
    media_max_mb_photo: int = 10
    media_max_mb_audio: int = 15
    media_max_mb_video: int = 50
    media_inline_max_mb: int = 15  # nhỏ hơn mức này thì nhúng thẳng vào request, lớn hơn (và mọi video) tải lên Files API
    media_upload_timeout: int = 120
    media_keep_hours: int = 24
    media_followup_turns: int = 3  # hỏi tiếp về tệp trong N lượt gần nhất của người dùng ...
    media_followup_minutes: int = 30  # ... và chưa quá N phút
    user_media_per_hour: int = 20
    # Công cụ web: read_web_page (đọc link) và web_search (tìm Google qua Gemini)
    web_tools: bool = True
    web_search: bool = True
    web_max_chars: int = 8000
    web_fetch_timeout: int = 15
    web_search_per_day: int = 100
    # Nguồn tìm web: auto (Gemini Google Search, lỗi/hết hạn mức thì Tavily rồi Brave nếu có khoá) | gemini | tavily | brave
    web_search_provider: str = "auto"
    tavily_api_key: str = ""
    github_projects_token: str = ""  # khoá GitHub cho dự án của các agent (đẩy nhánh, mở pull request)
    brave_api_key: str = ""
    # URL hoặc email liên hệ gửi kèm User-Agent khi đọc trang (Wikipedia chặn bot không có thông tin liên hệ)
    web_contact: str = ""
    schedule_api_key: str = ""
    # Ai được giao lịch cho người khác qua bot lịch: "owner" (owner và leader từng nhóm) hoặc "all"
    assign_allowed: str = "owner"
    # Câu trả lời nhiều dòng: off (một tin) | line (mỗi dòng một tin) | paragraph (mỗi đoạn một tin); tối đa N tin, nghỉ giữa các tin
    reply_split: str = "line"
    reply_max_parts: int = 6
    reply_part_delay_ms: int = 700
    zalo_session_file: Path = Path(SESSION_REL)
    # Thư mục hệ thống tự quản lý: log, khoá tiến trình, trạng thái (xem bot/userdata_paths.py)
    system_dir: Path = Path(SYSTEM_REL)
    # Túp lều: mỗi người / nhóm Zalo một thư mục (memorydata_<dd-mm-yyyy>.txt, lost_memory/, session_history.txt)
    huts_dir: Path = Path(HUTS_REL)
    projects_dir: Path = Path(PROJECTS_REL)  # dự án các agent làm chung
    # Quy tắc chung của bot (SYSTEM.md) nằm ở hàng rào, không trong căn hộ: bot không tự sửa được
    system_file: Path = Path(SYSTEM_FILE_REL)
    # Ai bật/tắt bot: "process" (giao diện tự bật tiến trình nền) hoặc "systemd" (VPS: service pylos-bot)
    bot_supervisor: str = "process"
    # Trang quản lý trên VPS mà ứng dụng ở máy này điều khiển (xem gate/side_gate/vps/remote_server.py)
    remote_url: str = ""
    # Địa chỉ công khai của chính trang quản lý này khi chạy sau nginx (VPS), ví dụ https://unousgrowth.com.
    # Trình duyệt mở qua địa chỉ đó gửi Origin này; không đặt thì chỉ nhận Origin http://127.0.0.1:<cổng>.
    admin_public_url: str = ""
    remote_admin_token: str = ""
    # Đăng nhập trang quản lý bằng Google (OAuth client riêng của PyloS). Chỉ MỘT Gmail của chủ hệ thống, không phân quyền.
    admin_google_client_id: str = ""
    admin_google_client_secret: str = ""
    admin_email: str = ""
    # Cloudflare Workers AI (tạo ảnh): key nào dùng được model nào ghi ở lobby/office/model_calls/model_keys.md
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    # Bot tạo ảnh (tool create_image): model theo nhiệm vụ image trong SOUL.md; hạn mức riêng, không tính vào DAILY_TOKEN_BUDGET
    image_gen: bool = True
    image_steps: int = 4
    image_per_day: int = 50
    user_images_per_hour: int = 5
    # Tài liệu .docx / .md (tool create_document, edit_document, read_document): file nằm ở huts/<chat>/docs/
    doc_tools: bool = True
    docs_per_day: int = 100
    user_docs_per_hour: int = 10
    doc_max_mb: int = 10  # cỡ tối đa một tệp người dùng gửi vào
    doc_keep_days: int = 30  # tệp không đụng tới quá số ngày này thì xoá; 0 = giữ mãi

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None, base_dir: Path | None = None) -> Settings:
        if env is None:
            # Chỉ đọc src/pylos/management/owner/secrets/settings.env: exe được Windows bật lúc đăng nhập có thư mục làm việc bất kỳ,
            # tìm .env theo thư mục làm việc có thể đọc nhầm file của chương trình khác.
            candidate = APP_HOME / ENV_REL
            if candidate.is_file():
                for key, value in dotenv_values(candidate).items():
                    if key not in os.environ and value is not None:
                        os.environ[key] = value
                        LOADED_FROM_DOTENV.add(key)
            env = dict(os.environ)
        # Đường dẫn tương đối tính từ APP_HOME (thư mục chứa src/pylos/), không phụ thuộc nơi chạy.
        base = base_dir or PROJECT_ROOT

        def path(name: str, default: str) -> Path:
            p = Path(env.get(name, "").strip() or default)
            return p if p.is_absolute() else base / p

        receive_mode = env.get("RECEIVE_MODE", "").strip().lower() or "polling"
        if receive_mode not in ("polling", "webhook", "personal"):
            raise ConfigError(
                f"RECEIVE_MODE phải là 'polling', 'webhook' hoặc 'personal', đang là {receive_mode!r}"
            )

        reply_split = env.get("REPLY_SPLIT", "").strip().lower() or "line"
        if reply_split not in ("off", "line", "paragraph"):  # khớp SPLIT_MODES ở gate/main_gate/zalo/reply_formatting.py
            raise ConfigError(f"REPLY_SPLIT phải là off, line hoặc paragraph, đang là {reply_split!r}")
        assign_allowed = env.get("ASSIGN_ALLOWED", "").strip().lower() or "owner"
        if assign_allowed not in ("owner", "all"):
            raise ConfigError(f"ASSIGN_ALLOWED phải là 'owner' hoặc 'all', đang là {assign_allowed!r}")

        thinking_level = env.get("THINKING_LEVEL", "").strip().lower() or "low"
        if thinking_level not in ("low", "medium", "high"):
            raise ConfigError(f"THINKING_LEVEL phải là low, medium hoặc high, đang là {thinking_level!r}")

        bot_supervisor = env.get("BOT_SUPERVISOR", "").strip().lower() or "process"
        if bot_supervisor not in ("process", "systemd"):
            raise ConfigError(f"BOT_SUPERVISOR phải là 'process' hoặc 'systemd', đang là {bot_supervisor!r}")

        admin_email = env.get("ADMIN_EMAIL", "").strip().lower()
        if admin_email and (not re.fullmatch(r"[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+", admin_email)):
            raise ConfigError("ADMIN_EMAIL chỉ được đúng một Gmail (PyloS không phân quyền, không có danh sách)")
        client_id = env.get("ADMIN_GOOGLE_CLIENT_ID", "").strip()
        if client_id and not re.fullmatch(r"[\w-]+\.apps\.googleusercontent\.com", client_id):
            raise ConfigError("ADMIN_GOOGLE_CLIENT_ID phải có dạng 1234-abc.apps.googleusercontent.com")

        web_search_provider = env.get("WEB_SEARCH_PROVIDER", "auto").strip().lower() or "auto"
        if web_search_provider not in WEB_SEARCH_PROVIDERS:
            raise ConfigError(f"WEB_SEARCH_PROVIDER phải là một trong: {', '.join(WEB_SEARCH_PROVIDERS)}")
        return cls(
            zalo_bot_token=env.get("ZALO_BOT_TOKEN", "").strip(),
            gemini_api_key=env.get("GEMINI_API_KEY", "").strip(),
            gemini_model=env.get("GEMINI_MODEL", "").strip() or "gemini-3.1-flash-lite",
            owner_zalo_id=env.get("OWNER_ZALO_ID", "").strip(),
            allowed_chat_ids=_csv(env.get("ALLOWED_CHAT_IDS", "")),
            bot_triggers=_csv(env.get("BOT_TRIGGERS", "")) or ("/bot",),
            receive_mode=receive_mode,
            webhook_secret=env.get("WEBHOOK_SECRET", "").strip(),
            webhook_host=env.get("WEBHOOK_HOST", "").strip() or "127.0.0.1",
            webhook_port=_int(env, "WEBHOOK_PORT", 8080, minimum=1),
            data_dir=path("DATA_DIR", DATA_REL),
            workspace_dir=path("WORKSPACE_DIR", WORKSPACE_REL),
            log_dir=path("LOG_DIR", LOGS_REL),
            system_dir=path("SYSTEM_DIR", SYSTEM_REL),
            huts_dir=path("HUTS_DIR", HUTS_REL),
            projects_dir=path("PROJECTS_DIR", PROJECTS_REL),
            system_file=path("SYSTEM_FILE", SYSTEM_FILE_REL),
            log_level=env.get("LOG_LEVEL", "").strip().upper() or "INFO",
            history_turns=_int(env, "HISTORY_TURNS", 20, minimum=1),
            max_tool_rounds=_int(env, "MAX_TOOL_ROUNDS", 4),
            max_output_tokens=_int(env, "MAX_OUTPUT_TOKENS", 1024, minimum=1),
            llm_timeout_seconds=_int(env, "LLM_TIMEOUT_SECONDS", 60, minimum=1),
            user_rate_per_min=_int(env, "USER_RATE_PER_MIN", 6),
            chat_rate_per_min=_int(env, "CHAT_RATE_PER_MIN", 20),
            daily_token_budget=_int(env, "DAILY_TOKEN_BUDGET", 200000),
            thinking_level=thinking_level,
            model_shift=_bool(env, "MODEL_SHIFT", True),
            fallback_models=_csv(env["FALLBACK_MODELS"]) if "FALLBACK_MODELS" in env else ("gemini-3.5-flash-lite",),
            model_retry_minutes=_int(env, "MODEL_RETRY_MINUTES", 5),
            admin_token=env.get("ADMIN_TOKEN", "").strip(),
            admin_port=_int(env, "ADMIN_PORT", 8081, minimum=1),
            admin_show_history=_bool(env, "ADMIN_SHOW_HISTORY", True),
            gemini_trace=_bool(env, "GEMINI_TRACE", True),
            trace_days=_int(env, "TRACE_DAYS", 3),
            long_term_memory=_bool(env, "LONG_TERM_MEMORY", True),
            long_term_memory_chars=_int(env, "LONG_TERM_MEMORY_CHARS", 6000),
            allow_all_chats=_bool(env, "ALLOW_ALL_CHATS", False),
            zalo_imei=env.get("ZALO_IMEI", "").strip(),
            bot_names=_csv(env["BOT_NAMES"]) if "BOT_NAMES" in env else ("bot",),
            filter_ai=_bool(env, "FILTER_AI", True),
            filter_model=env.get("FILTER_MODEL", "").strip(),
            filter_workspace_dir=path("FILTER_WORKSPACE_DIR", FILTER_WORKSPACE_REL),
            residents_dir=path("RESIDENTS_DIR", RESIDENTS_REL),
            agent_keys_file=path("AGENT_KEYS_FILE", AGENT_KEYS_REL),
            filter_context_lines=_int(env, "FILTER_CONTEXT_LINES", 15),
            memorydata_keep=_int(env, "MEMORYDATA_KEEP", 5000),
            evaluate_messages=_int(env, "EVALUATE_MESSAGES", 50, minimum=1),
            memory_summary_words=_int(env, "MEMORY_SUMMARY_WORDS", 300),
            media_input=_bool(env, "MEDIA_INPUT", True),
            media_max_mb_photo=_int(env, "MEDIA_MAX_MB_PHOTO", 10, minimum=1),
            media_max_mb_audio=_int(env, "MEDIA_MAX_MB_AUDIO", 15, minimum=1),
            media_max_mb_video=_int(env, "MEDIA_MAX_MB_VIDEO", 50, minimum=1),
            media_inline_max_mb=_int(env, "MEDIA_INLINE_MAX_MB", 15, minimum=1),
            media_upload_timeout=_int(env, "MEDIA_UPLOAD_TIMEOUT", 120, minimum=1),
            media_keep_hours=_int(env, "MEDIA_KEEP_HOURS", 24, minimum=1),
            media_followup_turns=_int(env, "MEDIA_FOLLOWUP_TURNS", 3),
            media_followup_minutes=_int(env, "MEDIA_FOLLOWUP_MINUTES", 30),
            user_media_per_hour=_int(env, "USER_MEDIA_PER_HOUR", 20),
            web_tools=_bool(env, "WEB_TOOLS", True),
            web_search=_bool(env, "WEB_SEARCH", True),
            web_max_chars=_int(env, "WEB_MAX_CHARS", 8000, minimum=500),
            web_fetch_timeout=_int(env, "WEB_FETCH_TIMEOUT", 15, minimum=1),
            web_search_per_day=_int(env, "WEB_SEARCH_PER_DAY", 100),
            web_search_provider=web_search_provider,
            tavily_api_key=env.get("TAVILY_API_KEY", "").strip(),
            github_projects_token=env.get("GITHUB_PROJECTS_TOKEN", "").strip(),
            brave_api_key=env.get("BRAVE_API_KEY", "").strip(),
            web_contact=env.get("WEB_CONTACT", "").strip(),
            schedule_api_key=env.get("SCHEDULE_API_KEY", "").strip(),
            assign_allowed=assign_allowed,
            reply_split=reply_split,
            reply_max_parts=_int(env, "REPLY_MAX_PARTS", 6, minimum=1),
            reply_part_delay_ms=_int(env, "REPLY_PART_DELAY_MS", 700),
            zalo_session_file=path("ZALO_SESSION_FILE", SESSION_REL),
            bot_supervisor=bot_supervisor,
            remote_url=(env.get("REMOTE_URL", "").strip() or DEFAULT_REMOTE_URL).rstrip("/"),
            remote_admin_token=env.get("REMOTE_ADMIN_TOKEN", "").strip(),
            admin_public_url=env.get("ADMIN_PUBLIC_URL", "").strip().rstrip("/"),
            admin_google_client_id=env.get("ADMIN_GOOGLE_CLIENT_ID", "").strip(),
            admin_google_client_secret=env.get("ADMIN_GOOGLE_CLIENT_SECRET", "").strip(),
            admin_email=admin_email,
            cloudflare_account_id=env.get("CLOUDFLARE_ACCOUNT_ID", "").strip(),
            cloudflare_api_token=env.get("CLOUDFLARE_API_TOKEN", "").strip(),
            image_gen=_bool(env, "IMAGE_GEN", True),
            image_steps=_int(env, "IMAGE_STEPS", 4, minimum=1),
            image_per_day=_int(env, "IMAGE_PER_DAY", 50),
            user_images_per_hour=_int(env, "USER_IMAGES_PER_HOUR", 5),
            doc_tools=_bool(env, "DOC_TOOLS", True),
            docs_per_day=_int(env, "DOCS_PER_DAY", 100),
            user_docs_per_hour=_int(env, "USER_DOCS_PER_HOUR", 10),
            doc_max_mb=_int(env, "DOC_MAX_MB", 10, minimum=1),
            doc_keep_days=_int(env, "DOC_KEEP_DAYS", 30),
        )

    @property
    def personal(self) -> bool:
        return self.receive_mode == "personal"

    def require(self, *, zalo: bool = True, gemini: bool = True) -> None:
        """Dừng với thông báo rõ ràng nếu thiếu bí mật cần cho lệnh đang chạy."""
        missing = []
        if zalo and self.personal:
            from pylos.gate.main_gate.zalo.personal_account import load_session

            load_session(self.zalo_session_file, self.zalo_imei)  # ném ConfigError nếu chưa đăng nhập bằng QR
        elif zalo and not self.zalo_bot_token:
            missing.append("ZALO_BOT_TOKEN")
        if gemini and not self.gemini_api_key:
            missing.append("GEMINI_API_KEY")
        if missing:
            raise ConfigError(
                "Thiếu biến môi trường: " + ", ".join(missing)
                + ". Hãy điền vào src/pylos/management/owner/secrets/settings.env (hoặc trang Cài đặt của ứng dụng quản lý)."
            )
        if zalo and self.receive_mode == "webhook" and not (8 <= len(self.webhook_secret) <= 256):
            raise ConfigError("RECEIVE_MODE=webhook cần WEBHOOK_SECRET dài 8–256 ký tự.")

    @property
    def secrets(self) -> list[str]:
        return [
            s for s in (self.zalo_bot_token, self.gemini_api_key, self.webhook_secret, self.admin_token, self.zalo_imei,
                        self.schedule_api_key, self.remote_admin_token, self.admin_google_client_secret,
                        self.cloudflare_api_token, self.tavily_api_key, self.brave_api_key, self.github_projects_token)
            if s
        ]
