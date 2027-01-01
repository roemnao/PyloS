from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from pylos.gate.side_gate.vps import bot_process
from pylos.management.owner.admin_web import settings_file
from pylos.management.owner.admin_web.admin_web_server import AdminContext, create_app
from pylos.lobby.dispatch.shared.storage import FailedStore, GroupStore, HistoryStore, JsonObjectFile
from pylos.lobby.dispatch.clock.vietnam_time import today_vn

ADMIN_TOKEN = "admin-token-123456"
ZALO_TOKEN = "999:zalo-secret-token"
BASE = "http://127.0.0.1:8081"
AUTH = {"Authorization": f"Bearer {ADMIN_TOKEN}"}

ENV_TEXT = f"""# Chú thích đầu file
ZALO_BOT_TOKEN={ZALO_TOKEN}
GEMINI_API_KEY=
# Hạn mức
DAILY_TOKEN_BUDGET=1000
ADMIN_TOKEN={ADMIN_TOKEN}
DATA_DIR=data
HUTS_DIR=huts
WORKSPACE_DIR=workspace
SYSTEM_FILE=fence/SYSTEM.md
LOG_DIR=logs
OWNER_ZALO_ID=owner
"""


@pytest.fixture
def env_path(tmp_path, monkeypatch):
    for key in ("DATA_DIR", "WORKSPACE_DIR", "LOG_DIR", "ADMIN_TOKEN", "ZALO_BOT_TOKEN", "GEMINI_API_KEY",
                "ADMIN_SHOW_HISTORY", "DAILY_TOKEN_BUDGET", "OWNER_ZALO_ID"):
        monkeypatch.delenv(key, raising=False)
    path = tmp_path / ".env"
    path.write_text(ENV_TEXT, encoding="utf-8")
    (tmp_path / "workspace").mkdir()
    (tmp_path / "fence").mkdir()
    (tmp_path / "fence" / "SYSTEM.md").write_text("Bạn là trợ lý.", encoding="utf-8")
    return path


@pytest.fixture
def client(env_path, tmp_path):
    app = create_app(AdminContext(env_path, tmp_path), 8081)
    return TestClient(app, base_url=BASE)


# ---------- bảo mật ----------

def test_api_requires_token(client):
    assert client.get("/api/status").status_code == 401
    assert client.get("/api/status", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get("/api/status", headers={"Authorization": ADMIN_TOKEN}).status_code == 401
    assert client.get("/api/status", headers=AUTH).status_code == 200


def test_rejects_foreign_host(env_path, tmp_path):
    app = create_app(AdminContext(env_path, tmp_path), 8081)
    for base in ("http://evil.example:8081", "http://127.0.0.1:9999"):
        assert TestClient(app, base_url=base).get("/api/status", headers=AUTH).status_code == 400
    assert TestClient(app, base_url="http://localhost:8081").get("/api/status", headers=AUTH).status_code == 200


def test_public_url_host_allowed_behind_nginx(env_path, tmp_path):
    # nginx chuyển tiếp với Host của tên miền: chỉ nhận đúng host trong ADMIN_PUBLIC_URL, không nhận host lạ.
    app = create_app(AdminContext(env_path, tmp_path), 8081)
    public = TestClient(app, base_url="https://unousgrowth.com")
    assert public.get("/api/status", headers=AUTH).status_code == 400
    env_path.write_text(env_path.read_text(encoding="utf-8") + "ADMIN_PUBLIC_URL=https://unousgrowth.com/\n", encoding="utf-8")
    assert public.get("/api/status", headers=AUTH).status_code == 200
    assert public.get("/api/status").status_code == 401  # vẫn phải đăng nhập
    assert TestClient(app, base_url="https://UNOUSGROWTH.com").get("/api/status", headers=AUTH).status_code == 200
    assert TestClient(app, base_url="https://evil.example").get("/api/status", headers=AUTH).status_code == 400
    body = {"label": "Nhà"}
    ok = public.patch("/api/groups/g1", json=body, headers={**AUTH, "Origin": "https://unousgrowth.com"})
    assert ok.status_code == 200
    bad = public.patch("/api/groups/g1", json=body, headers={**AUTH, "Origin": "https://evil.example"})
    assert bad.status_code == 403


def test_rejects_cross_origin_writes(client):
    body = {"allowed": True}
    bad = client.patch("/api/groups/g1", json=body, headers={**AUTH, "Origin": "http://evil.example"})
    assert bad.status_code == 403
    cross = client.patch("/api/groups/g1", json=body, headers={**AUTH, "Sec-Fetch-Site": "cross-site"})
    assert cross.status_code == 403
    ok = client.patch("/api/groups/g1", json=body, headers={**AUTH, "Origin": BASE})
    assert ok.status_code == 200


def test_static_page_has_security_headers(client):
    page = client.get("/")
    assert page.status_code == 200 and "PyloS" in page.text
    assert "script-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["x-frame-options"] == "DENY"
    assert client.get("/static/admin_page.js").status_code == 200
    # Bộ giao diện chung (font, màu, sáng/tối) nằm ngay trong app: CSP chỉ cho tải từ chính nó.
    for path in ("/static/theme.css", "/static/theme.js", "/static/fonts/be-vietnam-pro-vietnamese-400-normal.woff2"):
        assert client.get(path).status_code == 200, path


def test_secrets_never_leave_the_server(client):
    for path in ("/api/status", "/api/settings", "/api/groups", "/api/tools"):
        text = client.get(path, headers=AUTH).text
        assert ZALO_TOKEN not in text and ADMIN_TOKEN not in text, path
    secrets = {s["key"]: s["set"] for s in client.get("/api/settings", headers=AUTH).json()["secrets"]}
    assert secrets == {"ZALO_BOT_TOKEN": True, "GEMINI_API_KEY": False, "WEBHOOK_SECRET": False, "SCHEDULE_API_KEY": False,
                       "ADMIN_GOOGLE_CLIENT_SECRET": False, "REMOTE_ADMIN_TOKEN": False,
                       "TAVILY_API_KEY": False, "GITHUB_PROJECTS_TOKEN": False, "BRAVE_API_KEY": False, "CLOUDFLARE_API_TOKEN": False}


# ---------- cài đặt / .env ----------

def test_settings_update_keeps_comments_and_backs_up(client, env_path):
    res = client.put("/api/settings", json={"values": {"DAILY_TOKEN_BUDGET": "5000", "BOT_TRIGGERS": "/bot,@Trợ lý"}}, headers=AUTH)
    assert res.status_code == 200, res.text
    text = env_path.read_text(encoding="utf-8")
    assert "DAILY_TOKEN_BUDGET=5000" in text and "# Hạn mức" in text and text.startswith("# Chú thích đầu file")
    assert text.index("DAILY_TOKEN_BUDGET") < text.index("ADMIN_TOKEN")  # giữ thứ tự dòng
    assert "BOT_TRIGGERS=/bot,@Trợ lý" in text
    assert env_path.with_name(".env.bak").read_text(encoding="utf-8") == ENV_TEXT
    fields = {f["key"]: f["value"] for f in client.get("/api/settings", headers=AUTH).json()["fields"]}
    assert fields["DAILY_TOKEN_BUDGET"] == "5000"


def test_memory_summary_words_is_a_setting(client, env_path):
    fields = {f["key"]: f for f in client.get("/api/settings", headers=AUTH).json()["fields"]}
    assert fields["MEMORY_SUMMARY_WORDS"]["value"] == "300" and fields["MEMORY_SUMMARY_WORDS"]["kind"] == "int"
    assert client.put("/api/settings", json={"values": {"MEMORY_SUMMARY_WORDS": "150"}}, headers=AUTH).status_code == 200
    assert "MEMORY_SUMMARY_WORDS=150" in env_path.read_text(encoding="utf-8")
    assert client.put("/api/settings", json={"values": {"MEMORY_SUMMARY_WORDS": "-1"}}, headers=AUTH).status_code == 400


def test_model_retry_minutes_is_a_setting(client, env_path):
    fields = {f["key"]: f for f in client.get("/api/settings", headers=AUTH).json()["fields"]}
    field = fields["MODEL_RETRY_MINUTES"]
    assert field["value"] == "5" and field["kind"] == "int" and field["group"] == "Gemini"
    keys = list(fields)
    assert keys.index("MODEL_RETRY_MINUTES") == keys.index("FALLBACK_MODELS") + 1  # cạnh ô model dự phòng
    assert client.put("/api/settings", json={"values": {"MODEL_RETRY_MINUTES": "0"}}, headers=AUTH).status_code == 200
    assert "MODEL_RETRY_MINUTES=0" in env_path.read_text(encoding="utf-8")
    from pylos.lobby.dispatch.shared.config import Settings

    assert Settings.from_env(settings_file.read_values(env_path), base_dir=env_path.parent).model_retry_minutes == 0
    assert client.put("/api/settings", json={"values": {"MODEL_RETRY_MINUTES": "abc"}}, headers=AUTH).status_code == 400


@pytest.mark.parametrize("values", [
    {"DAILY_TOKEN_BUDGET": "abc"},
    {"HISTORY_TURNS": "0"},
    {"RECEIVE_MODE": "pigeon"},
    {"GEMINI_MODEL": "x\nADMIN_TOKEN=hacked"},
    {"GEMINI_MODEL": "x # comment"},
    {"ADMIN_TOKEN": "hacked"},
    {"DATA_DIR": "C:/Windows"},
])
def test_settings_rejects_bad_or_forbidden_values(client, env_path, values):
    assert client.put("/api/settings", json={"values": values}, headers=AUTH).status_code == 400
    assert env_path.read_text(encoding="utf-8") == ENV_TEXT


def test_secret_is_write_only(client, env_path):
    res = client.put("/api/secrets/GEMINI_API_KEY", json={"value": "new-gemini-key"}, headers=AUTH)
    assert res.status_code == 200
    assert "GEMINI_API_KEY=new-gemini-key" in env_path.read_text(encoding="utf-8")
    assert "new-gemini-key" not in client.get("/api/settings", headers=AUTH).text
    assert client.put("/api/secrets/ADMIN_TOKEN", json={"value": "x"}, headers=AUTH).status_code == 404
    assert client.put("/api/secrets/WEBHOOK_SECRET", json={"value": "short"}, headers=AUTH).status_code == 400


def test_envfile_appends_missing_keys(tmp_path):
    path = tmp_path / ".env"
    path.write_text("# a\nA=1\n", encoding="utf-8")
    settings_file.update(path, {"B": "2", "A": "3"})
    assert path.read_text(encoding="utf-8") == "# a\nA=3\nB=2\n"
    fresh = tmp_path / "new.env"
    settings_file.update(fresh, {"ADMIN_TOKEN": "t"})
    assert fresh.read_text(encoding="utf-8") == "ADMIN_TOKEN=t\n"


# ---------- nhóm: giao diện và bot cùng ghi groups.txt ----------

def test_group_changes_reach_running_bot_without_clobbering(client, tmp_path):
    bot_store = GroupStore(tmp_path / "data" / "group_settings.txt")  # bản bot đang giữ trong RAM
    assert not bot_store.get("g1").allowed

    res = client.patch("/api/groups/g1", json={"allowed": True, "mode": "all", "label": "Nhà mình"}, headers=AUTH)
    assert res.json() == {"chat_id": "g1", "allowed": True, "mode": "all", "model_mode": "flexible", "label": "Nhà mình"}
    state = bot_store.get("g1")
    assert state.allowed and state.mode == "all" and state.label == "Nhà mình"

    bot_store.set_mode("g2", "all")  # bot ghi sau: không được làm mất thay đổi của giao diện
    again = GroupStore(tmp_path / "data" / "group_settings.txt")
    assert again.get("g1").label == "Nhà mình" and again.get("g2").mode == "all"

    assert client.patch("/api/groups/g1", json={"mode": "loud"}, headers=AUTH).status_code == 400


def test_groups_list_includes_seen_but_not_allowed_chats(client, tmp_path):
    JsonObjectFile(tmp_path / "data" / "chat_activity.txt").write({
        "new-group": {"type": "GROUP", "last_seen": 2, "last_name": "An"},
        "owner": {"type": "PRIVATE", "last_seen": 1, "last_name": "Chủ"},
    })
    rows = {r["chat_id"]: r for r in client.get("/api/groups", headers=AUTH).json()["groups"]}
    assert not rows["new-group"]["allowed"] and rows["new-group"]["last_name"] == "An"
    assert rows["owner"]["owner_private"]
    assert rows["new-group"]["leaders"] == [] and not rows["new-group"]["leaders_all"]


def test_groups_list_shows_leaders(client, tmp_path):
    GroupStore(tmp_path / "data" / "group_settings.txt").set_leaders("g1", add=["u-an"])
    rows = {r["chat_id"]: r for r in client.get("/api/groups", headers=AUTH).json()["groups"]}
    assert rows["g1"]["leaders"] == ["u-an"]
    GroupStore(tmp_path / "data" / "group_settings.txt").set_team("g1", "Thiết kế", add=["u-an", "u-binh"])
    rows = {r["chat_id"]: r for r in client.get("/api/groups", headers=AUTH).json()["groups"]}
    assert rows["g1"]["teams"] == [{"name": "Thiết kế", "members": 2}]


# ---------- hội thoại ----------

def test_history_view_and_toggle(client, env_path, tmp_path):
    HistoryStore(tmp_path / "huts").append("g1", "user", "xin chào", uid="u", name="An")
    data = client.get("/api/history/g1", headers=AUTH).json()
    assert data["messages"][0]["text"] == "xin chào" and data["messages"][0]["name"] == "An"
    for evil in ("..%2F..%2F.env", "..%5C..%5C.env", "....env"):
        res = client.get(f"/api/history/{evil}", headers=AUTH)
        assert res.status_code == 404 or res.json()["messages"] == [], evil
        assert ZALO_TOKEN not in res.text
    assert client.delete("/api/groups/g1/history", headers=AUTH).json() == {"ok": True}
    assert client.get("/api/history/g1", headers=AUTH).json()["messages"] == []

    env_path.write_text(ENV_TEXT + "ADMIN_SHOW_HISTORY=false\n", encoding="utf-8")
    assert client.get("/api/history/g1", headers=AUTH).status_code == 403


# ---------- chỉ dẫn ----------

def test_workspace_edit_with_backup(client, tmp_path):
    assert client.get("/api/workspace/SYSTEM", headers=AUTH).json()["content"] == "Bạn là trợ lý."
    res = client.put("/api/workspace/SYSTEM", json={"content": "Trợ lý mới\r\n"}, headers=AUTH)
    assert res.status_code == 200
    assert (tmp_path / "fence" / "SYSTEM.md").read_text(encoding="utf-8") == "Trợ lý mới\n"  # SYSTEM.md ở hàng rào, sao lưu ở workspace
    backups = list((tmp_path / "workspace" / ".backup").glob("SYSTEM-*.md"))
    assert len(backups) == 1 and backups[0].read_text(encoding="utf-8") == "Bạn là trợ lý."
    assert client.get("/api/workspace/MEMORY", headers=AUTH).json()["content"] == ""
    for name in ("README", "..%2F..%2F.env", "system"):
        assert client.get(f"/api/workspace/{name}", headers=AUTH).status_code == 404


def test_workspace_lists_every_md_of_both_bots(client, tmp_path):
    main = tmp_path / "workspace"
    (main / "notes").mkdir(parents=True, exist_ok=True)
    (main / ".backup").mkdir(exist_ok=True)
    (main / "notes" / "a.md").write_text("ghi chú", encoding="utf-8")
    (main / ".backup" / "old.md").write_text("cũ", encoding="utf-8")
    (main / "secret.txt").write_text("không phải md", encoding="utf-8")
    other = tmp_path / "src" / "pylos" / "residential" / "residents" / "filter" / "workspace"
    other.mkdir(parents=True, exist_ok=True)
    (other / "experience.md").write_text("lỗi cũ", encoding="utf-8")

    files = client.get("/api/workspace", headers=AUTH).json()["files"]
    assert sorted(files) == sorted(["SYSTEM", "MEMORY", "main/notes/a.md", "filter/experience.md",
                                    "agents/mira/SOUL.md", "agents/khoa/SOUL.md"])
    assert client.get("/api/workspace/filter/experience.md", headers=AUTH).json()["content"] == "lỗi cũ"
    assert client.put("/api/workspace/main/notes/a.md", json={"content": "mới"}, headers=AUTH).status_code == 200
    assert (main / "notes" / "a.md").read_text(encoding="utf-8") == "mới"
    assert len(list((main / ".backup").glob("main__notes__a-*.md"))) == 1
    for name in ("main/.backup/old.md", "main/secret.txt", "main/..%2F..%2F.env", "filter/new.md"):
        assert client.get(f"/api/workspace/{name}", headers=AUTH).status_code == 404, name
        assert client.put(f"/api/workspace/{name}", json={"content": "x"}, headers=AUTH).status_code == 404, name


# ---------- log, tin lỗi, chat thử, tool, điều khiển ----------

def test_logs_group_tracebacks_and_filter(client, tmp_path):
    (tmp_path / "logs").mkdir()
    (tmp_path / "logs" / "bot.log").write_text(
        "2026-10-22 07:00:00,001 INFO bot: khởi động\n"
        "2026-10-22 07:00:01,001 ERROR pylos.residential.residents.pylos.message_handler: hỏng\nTraceback (most recent call last):\n  File x\n"
        "2026-10-22 07:00:02,001 WARNING bot: cảnh báo\n",
        encoding="utf-8",
    )
    entries = client.get("/api/logs?n=10", headers=AUTH).json()["entries"]
    assert [e["level"] for e in entries] == ["INFO", "ERROR", "WARNING"]
    assert "Traceback" in entries[1]["text"]
    errors = client.get("/api/logs?level=ERROR", headers=AUTH).json()["entries"]
    assert [e["level"] for e in errors] == ["ERROR"]
    assert client.get("/api/logs?source=../../.env", headers=AUTH).status_code == 404


def test_failed_list_and_dismiss(client, tmp_path):
    store = FailedStore(tmp_path / "data" / "failed_replies.txt")
    store.add("g1", "câu trả lời", "[500] lỗi")
    [item] = client.get("/api/failed", headers=AUTH).json()["items"]
    assert item["text"] == "câu trả lời"
    res = client.post(f"/api/failed/{item['id']}/dismiss", headers=AUTH).json()
    assert res["ok"]
    assert client.get("/api/failed", headers=AUTH).json()["items"] == []
    assert client.post(f"/api/failed/{item['id']}/dismiss", headers=AUTH).status_code == 404


def test_playground_uses_echo_without_key_and_keeps_group_history_clean(client, tmp_path):
    res = client.post("/api/playground", json={"messages": [{"role": "user", "text": "chào bot"}]}, headers=AUTH).json()
    assert res["ok"] and res["echo"] and "chào bot" in res["reply"]
    assert not (tmp_path / "huts").exists()
    assert client.post("/api/playground", json={"messages": []}, headers=AUTH).status_code == 400


def test_tools_list_has_only_builtin_tools_by_default(client):
    from pylos.residential.residents.pylos import discover

    names = [t["name"] for t in client.get("/api/tools", headers=AUTH).json()["tools"]]
    assert names == discover().names() and "read_chat_history" in names


def test_bot_control_uses_gateway(client, monkeypatch):
    calls = []

    def fake_start(settings, service):
        calls.append(service.name)
        return bot_process.Result(0, "Đã bật bot")

    monkeypatch.setattr(bot_process, "start", fake_start)
    assert client.post("/api/bot/start", headers=AUTH).json() == {"ok": True, "message": "Đã bật bot"}
    assert calls == ["bot"]
    assert client.post("/api/bot/explode", headers=AUTH).status_code == 404


def test_status_reports_alerts_and_stats(client, tmp_path):
    JsonObjectFile(tmp_path / "data" / "daily_stats.txt").write({today_vn(): {"received": 3, "replied": 2, "tokens": 1500}})
    JsonObjectFile(tmp_path / "data" / "token_usage.txt").write({"day": today_vn(), "tokens": 1500})
    data = client.get("/api/status", headers=AUTH).json()
    assert data["today"]["received"] == 3 and data["tokens_today"] == 1500
    assert any("GEMINI_API_KEY" in a for a in data["alerts"])
    assert any("hạn mức" in a for a in data["alerts"])
    assert data["running"] is False


# ---------- đăng nhập acc Zalo cá nhân bằng QR ----------

def test_zalo_qr_login_saves_session_and_enables_personal(client, env_path, tmp_path, monkeypatch):
    import time

    from pylos.gate.main_gate.zalo import qr_login

    class FakeLogin:
        def __init__(self, *args, **kwargs):
            self.status = qr_login.QrStatus(state=qr_login.WAITING_SCAN, image="UE5H", message="Quét mã")

        def report(self, state, message="", **extra):
            self.status = qr_login.QrStatus(state=state, message=message, display_name=extra.get("display_name", ""))

        def run(self):
            self.report(qr_login.SUCCESS, "Đã kết nối acc An.", display_name="An")
            return qr_login.ZaloSession(cookies={"zpw_sek": "x"}, imei="imei-1", display_name="An")

        def cancel(self):
            pass

    monkeypatch.setattr(qr_login, "QrLogin", FakeLogin)
    assert client.get("/api/zalo-login", headers=AUTH).json()["state"] == "idle"
    assert client.post("/api/zalo-login/start", headers=AUTH).status_code == 200
    for _ in range(50):
        data = client.get("/api/zalo-login", headers=AUTH).json()
        if data["state"] == "success" and "RECEIVE_MODE" in data["message"]:
            break
        time.sleep(0.05)
    assert data["state"] == "success" and data["session"]["exists"] and data["session"]["display_name"] == "An"
    assert "imei-1" not in str(data) and "zpw_sek" not in str(data)  # không lộ phiên đăng nhập ra API
    assert "RECEIVE_MODE=personal" in env_path.read_text(encoding="utf-8")
    assert json.loads((tmp_path / "src" / "pylos" / "management" / "owner" / "secrets" / "zalo_login_session.json").read_text(encoding="utf-8"))["imei"] == "imei-1"


def test_update_button_asks_gui_to_update_and_shows_pending(client, tmp_path, monkeypatch):
    from pylos.lobby.dispatch.updater import auto_update

    (tmp_path / "src" / "pylos" / "management" / "owner" / "runtime").mkdir(parents=True, exist_ok=True)
    (tmp_path / "src" / "pylos" / "management" / "owner" / "runtime" / "pending_updates.txt").write_text("3", encoding="utf-8")
    assert client.get("/api/status", headers=AUTH).json()["updates_pending"] == 3

    monkeypatch.setattr(auto_update, "unavailable_reason", lambda: None)
    monkeypatch.setattr(bot_process, "gui_running", lambda settings: True)
    res = client.post("/api/update", headers=AUTH).json()
    assert res["ok"] and (tmp_path / "src" / "pylos" / "management" / "owner" / "runtime" / "update.request").exists()

    monkeypatch.setattr(auto_update, "unavailable_reason", lambda: "Đang chạy ZaloBot.exe")
    assert client.post("/api/update", headers=AUTH).json() == {"ok": False, "message": "Đang chạy ZaloBot.exe"}


def test_memorydata_api_shows_filter_result_and_respects_history_switch(client, env_path, tmp_path):
    from pylos.lobby.dispatch.shared.storage import MemoryDataStore

    store = MemoryDataStore(tmp_path / "huts")
    store.add_user("g1", msg_id="1", uid="u", name="An", text="tán gẫu", is_text=True,
                   decision={"passed": False, "stage": "ai", "reason": "nói với nhau"})
    store.add_model("g1", "chào")
    data = client.get("/api/memorydata/g1", headers=AUTH).json()
    assert [(m["role"], m["text"], (m["filter"] or {}).get("passed")) for m in data["messages"]] == [
        ("user", "tán gẫu", False), ("model", "chào", None)]

    env_path.write_text(ENV_TEXT + "ADMIN_SHOW_HISTORY=false\n", encoding="utf-8")
    assert client.get("/api/memorydata/g1", headers=AUTH).status_code == 403


# ---------- đăng nhập bằng Google (OAuth riêng của PyloS, một Gmail, không qua web bot lịch) ----------

def test_auth_endpoints_open_but_everything_else_needs_a_token(client):
    assert client.get("/api/auth/options").json() == {"google": False}  # chưa cấu hình Google
    assert client.get("/api/status", headers={"Authorization": "Bearer chua-dang-nhap"}).status_code == 401
    assert client.post("/api/auth/google/start").status_code == 400
    assert client.post("/api/auth/google/poll", json={"code": "../../x"}).status_code == 400


def test_session_tokens_expire_and_are_capped():
    from pylos.management.owner.admin_web.admin_sessions import MAX_SESSIONS, AdminSessions

    now = [0.0]
    sessions = AdminSessions(ttl=100, clock=lambda: now[0])
    token = sessions.issue("a@gmail.com")
    assert sessions.valid(token) and not sessions.valid("") and not sessions.valid("khac")
    now[0] = 101
    assert not sessions.valid(token)
    first = sessions.issue()
    for _ in range(MAX_SESSIONS + 3):
        now[0] += 1
        sessions.issue()
    assert not sessions.valid(first)


def test_rollback_endpoint_needs_auth_and_reports_state(client):
    assert client.get("/api/rollback").status_code == 401
    body = client.get("/api/rollback", headers=AUTH).json()
    assert body == {"last_good": "", "held": None}
    # Chưa có mốc bản tốt: báo lỗi rõ ràng, không đụng vào git.
    res = client.post("/api/rollback", headers=AUTH, json={}).json()
    assert res["ok"] is False and "mốc bản tốt" in res["message"]


def test_page_and_every_asset_it_links_are_served(client):
    """Sau khi dời ui/admin sang management/owner/admin_web: trang, css/js và font mà css trỏ tới phải còn tải được."""
    import re

    page = client.get("/")
    assert page.status_code == 200
    assets = re.findall(r'(?:href|src)="/?(static/[^"]+)"', page.text)
    assert assets, "index.html không còn trỏ tới file tĩnh nào"
    for asset in assets:
        resp = client.get("/" + asset)
        assert resp.status_code == 200, asset
        if asset.endswith(".css"):
            for font in re.findall(r"url\(([^)]+)\)", resp.text):
                assert client.get("/static/" + font.strip("'\"")).status_code == 200, font


def test_group_model_mode_and_held_model_are_exposed(client, tmp_path):
    from pylos.lobby.dispatch.shared.storage import ActiveModelStore

    assert client.patch("/api/groups/g1", json={"model_mode": "fixed"}, headers=AUTH).json()["model_mode"] == "fixed"
    assert client.patch("/api/groups/g1", json={"model_mode": "lung tung"}, headers=AUTH).status_code == 400
    ActiveModelStore(tmp_path / "huts").set("g1", profile="coding", model="gemini-4-hydrogen", thinking="medium")
    data = client.get("/api/groups", headers=AUTH).json()
    row = next(g for g in data["groups"] if g["chat_id"] == "g1")
    assert row["model_mode"] == "fixed" and row["active_model"]["model"] == "gemini-4-hydrogen"
    assert data["model_modes"] == ["flexible", "fixed"]


# ---------- khởi động lại giao diện ----------

class _NowTimer:
    """Thay threading.Timer: chạy ngay, để test không phải chờ."""

    def __init__(self, delay, func, args=None):
        self.func, self.args = func, args or []

    def start(self):
        self.func(*self.args)


def test_restart_admin_uses_desktop_hook(env_path, tmp_path, monkeypatch):
    from pylos.management.owner.admin_web import admin_web_server

    monkeypatch.setattr(admin_web_server.threading, "Timer", _NowTimer)
    calls = []
    app = create_app(AdminContext(env_path, tmp_path, restart=lambda: calls.append("gui")), 8081)
    res = TestClient(app, base_url=BASE).post("/api/admin/restart", headers=AUTH).json()
    assert res["ok"] and calls == ["gui"]


def test_restart_admin_relaunches_standalone_server(client, monkeypatch):
    from pylos.management.owner.admin_web import admin_web_server

    monkeypatch.setattr(admin_web_server.threading, "Timer", _NowTimer)
    calls = []
    monkeypatch.setattr(bot_process, "relaunch_admin", lambda settings: calls.append(settings))
    res = client.post("/api/admin/restart", headers=AUTH).json()
    assert res["ok"] and len(calls) == 1
    assert client.post("/api/admin/restart").status_code == 401


@pytest.mark.parametrize("systemd", [True, False])
def test_relaunch_admin_exits_for_systemd_or_spawns_new(systemd, env_path, tmp_path, monkeypatch):
    from pylos.lobby.dispatch.shared.config import Settings

    settings = Settings.from_env({**settings_file.read_values(env_path)}, base_dir=tmp_path)
    bot_process.write_pid(settings, bot_process.ADMIN)
    monkeypatch.setattr(bot_process, "under_systemd", lambda: systemd)
    spawned, exits = [], []
    monkeypatch.setattr(bot_process, "_spawn", lambda service: spawned.append(service))
    monkeypatch.setattr(bot_process.os, "_exit", lambda code: exits.append(code))
    bot_process.relaunch_admin(settings)
    if systemd:
        # systemd (Restart=on-failure) tự bật lại: chỉ cần thoát với mã lỗi, không tự bật bản mới.
        assert exits == [bot_process.EXIT_ADMIN_RESTART] and spawned == []
    else:
        assert exits == [0] and spawned == [bot_process.ADMIN]
        assert bot_process.read_pid(settings, bot_process.ADMIN) is None


def test_under_systemd_reads_invocation_id(monkeypatch):
    monkeypatch.setenv("INVOCATION_ID", "abc")
    monkeypatch.setattr(bot_process.os, "name", "posix")
    assert bot_process.under_systemd()
    monkeypatch.delenv("INVOCATION_ID")
    assert not bot_process.under_systemd()


def test_long_term_memory_api_returns_md_files_of_that_chat(client, env_path, tmp_path):
    from pylos.lobby.dispatch.shared.long_term_memory import LongTermMemory

    LongTermMemory(tmp_path / "huts").append_term("g1", "coin", [], "điểm nội bộ", "An")
    files = client.get("/api/long_term_memory/g1", headers=AUTH).json()["files"]
    assert [f["name"] for f in files] == ["glossary.md"] and "điểm nội bộ" in files[0]["text"]
    assert client.get("/api/long_term_memory/g2", headers=AUTH).json()["files"] == []

    env_path.write_text(ENV_TEXT + "ADMIN_SHOW_HISTORY=false\n", encoding="utf-8")
    assert client.get("/api/long_term_memory/g1", headers=AUTH).status_code == 403


def test_trace_api_lists_calls_checks_chat_and_respects_history_switch(client, env_path, tmp_path):
    from pylos.lobby.office.model_calls.call_trace import CallTrace, trace_chat, trace_message
    from pylos.lobby.dispatch.shared.config import Settings

    settings = Settings.from_env({"HUTS_DIR": "huts", "ZALO_BOT_TOKEN": "t"}, base_dir=tmp_path)
    trace_chat("g1")
    trace_message("1", "An: coin là gì")
    CallTrace(lambda: settings).record(kind="filter", model="m", system="CHỈ DẪN", contents="TIN MỚI")
    trace_chat("")

    chats = client.get("/api/trace", headers=AUTH).json()["chats"]
    assert [c["chat_id"] for c in chats] == ["g1"]
    listing = client.get("/api/trace/g1", headers=AUTH).json()
    call = listing["calls"][0]
    assert (call["kind"], call["message"]) == ("filter", "An: coin là gì")
    detail = client.get(f"/api/trace/g1/{listing['date']}/{call['id']}", headers=AUTH).json()
    assert detail["system"] == "CHỈ DẪN" and detail["contents"][0]["parts"][0]["text"] == "TIN MỚI"
    assert client.get("/api/trace/nope", headers=AUTH).status_code == 404
    assert client.get("/api/trace/..%2Fdata", headers=AUTH).status_code == 404
    assert client.get(f"/api/trace/g1/{listing['date']}/9", headers=AUTH).status_code == 404

    env_path.write_text(ENV_TEXT + "ADMIN_SHOW_HISTORY=false\n", encoding="utf-8")
    assert client.get("/api/trace", headers=AUTH).status_code == 403
    assert client.get("/api/trace/g1", headers=AUTH).status_code == 403


def test_owner_marks_a_room_message_as_fake(client, env_path, tmp_path):
    from pylos.residential.common_room.chat_room.room_store import RoomStore

    store = RoomStore(AdminContext(env_path, tmp_path).settings().huts_dir)
    fake = store.append("khoa", "Khoa", "Tôi đã làm xong rồi", tools=[])
    assert client.post(f"/api/room/messages/{fake['id']}/retract", headers=AUTH).json()["ok"]
    first = client.get("/api/room", headers=AUTH).json()["messages"][0]
    assert first["retracted"]["by"] == "Chủ"
    assert client.post("/api/room/messages/sai/retract", headers=AUTH).status_code == 400


def test_owner_sends_a_picture_and_sets_a_look(client, env_path, tmp_path):
    png = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhWpA+gAAAABJRU5ErkJggg=="
    sent = client.post("/api/room/messages", json={"text": "", "image": png}, headers=AUTH).json()["message"]
    assert sent["image"].endswith(".png") and sent["text"] == "(gửi một ảnh)"
    assert client.get(f"/api/room/images/{sent['image']}", headers=AUTH).json()["data"] == png
    assert client.get(f"/api/room/images/{sent['image']}").status_code == 401
    assert client.get("/api/room/images/..%2Flooks.txt", headers=AUTH).status_code == 404
    assert client.post("/api/room/messages", json={"text": "x", "image": "data:image/png;base64,aGVsbG8="}, headers=AUTH).status_code == 400

    assert client.put("/api/room/looks/mira", json={"color": "#AABBCC", "avatar": png}, headers=AUTH).status_code == 200
    assert client.get("/api/room/looks", headers=AUTH).json()["looks"]["mira"] == {"color": "#aabbcc", "avatar": png}
    assert client.put("/api/room/looks/mira", json={"avatar": ""}, headers=AUTH).json()["look"] == {"color": "#aabbcc"}
    assert client.put("/api/room/looks/mira", json={"color": "red"}, headers=AUTH).status_code == 400
    assert client.put("/api/room/looks/ai-do", json={}, headers=AUTH).status_code == 404
