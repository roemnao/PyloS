"""Trang Agent và Nhóm agent: API sửa sổ agent, cài đặt nhóm, tin của chủ."""

from __future__ import annotations

import pytest

from pylos.gate.side_gate.vps import bot_process
from pylos.lobby.dispatch.clock.vietnam_time import today_vn
from pylos.lobby.dispatch.shared.text_files import JsonObjectFile
from pylos.management.owner.admin_web.admin_web_server import AdminContext
from pylos.residential.common_room.chat_room.room_store import RoomStore

from test_admin import AUTH, client, env_path  # noqa: F401 - fixture dùng chung


@pytest.fixture
def web(client):  # noqa: F811
    client.headers.update(AUTH)
    return client


def test_needs_the_token(client):  # noqa: F811
    for method, path in (("GET", "/api/agents"), ("POST", "/api/agents"), ("GET", "/api/room"), ("POST", "/api/room/messages"),
                         ("PUT", "/api/room/settings"), ("DELETE", "/api/room/messages")):
        assert client.request(method, path).status_code == 401, path


def test_manage_one_agent(web):
    names = [a["name"] for a in web.get("/api/agents").json()["agents"]]
    assert names == ["Pylos", "Mira", "Khoa"]
    made = web.post("/api/agents", json={"name": "Na", "role": "viết lách", "tools": ["web_search", "save_term"]}).json()["agent"]
    assert made["id"] == "na" and made["tools"] == ["web_search"]
    assert "viết lách" in web.get("/api/workspace/agents/na/SOUL.md").json()["content"]
    assert web.put("/api/workspace/agents/na/SOUL.md", json={"content": "mới"}).status_code == 200
    assert web.patch("/api/agents/na", json={"enabled": False, "model": "gemini-x"}).json()["agent"]["enabled"] is False
    assert web.delete("/api/agents/na").status_code == 200
    assert web.get("/api/workspace/agents/na/SOUL.md").status_code == 404


@pytest.mark.parametrize("method, path, body, status", [
    ("POST", "/api/agents", {}, 400), ("POST", "/api/agents", {"name": "Mira"}, 400), ("POST", "/api/agents", {"name": 5}, 400),
    ("PATCH", "/api/agents/mira", {}, 400), ("PATCH", "/api/agents/mira", {"enabled": "có"}, 400),
    ("PATCH", "/api/agents/none", {"role": "x"}, 404), ("DELETE", "/api/agents/pylos", None, 400), ("DELETE", "/api/agents/none", None, 404),
    ("POST", "/api/room/messages", {"text": "  "}, 400), ("POST", "/api/room/messages", {"text": "x" * 2001}, 400),
    ("PUT", "/api/room/settings", {}, 400), ("PUT", "/api/room/settings", {"la": 1}, 400),
    ("PUT", "/api/room/settings", {"paused": 1}, 400), ("PUT", "/api/room/settings", {"hourly_limit": "9"}, 400),
    ("PUT", "/api/room/settings", {"hourly_limit": True}, 400),
])
def test_bad_requests(web, method, path, body, status):
    assert web.request(method, path, json=body).status_code == status


def test_room_messages_settings_and_clear(web):
    assert web.post("/api/room/messages", json={"text": " @Mira ơi "}).json()["message"]["to"] == ["mira"]
    room = web.get("/api/room").json()
    assert [(m["from"], m["text"]) for m in room["messages"]] == [("owner", "@Mira ơi")]
    assert web.put("/api/room/settings", json={"paused": True, "hourly_limit": 5}).json()["settings"]["hourly_limit"] == 5
    assert web.get("/api/room").json()["settings"]["paused"] is True
    web.delete("/api/room/messages")
    assert web.get("/api/room").json()["messages"] == []


def test_state_of_a_stopped_bot_or_an_old_day_is_not_shown_as_live(web, tmp_path, env_path, monkeypatch):  # noqa: F811
    settings = AdminContext(env_path, tmp_path).settings()
    from pylos.lobby.dispatch.shared.userdata_paths import AGENTS_ROOM_STATE_FILE
    file = JsonObjectFile(settings.system_dir / AGENTS_ROOM_STATE_FILE)
    live = {"status": "running", "day": today_vn(), "speaking": ["mira"], "used": {"mira": {"tokens": 7, "messages": 1}},
            "pending": [{"agent": "khoa", "due": 1}]}
    file.write(live)
    state = web.get("/api/room").json()["state"]
    assert (state["status"], state["speaking"], state["pending"], state["tokens"]) == ("stopped", [], [], 7)
    monkeypatch.setattr(bot_process, "is_running", lambda *_: True)
    agents = {a["id"]: a for a in web.get("/api/agents").json()["agents"]}
    assert agents["mira"]["speaking"] and agents["khoa"]["waiting"] and agents["mira"]["today"]["tokens"] == 7
    file.write({**live, "day": "2020-01-01"})
    assert web.get("/api/room").json()["state"]["tokens"] == 0


def test_private_tasks_follow_the_history_switch(web, tmp_path, env_path):  # noqa: F811
    settings = AdminContext(env_path, tmp_path).settings()
    RoomStore(settings.huts_dir).append("pylos", "Pylos", "@Khoa tính giúp", kind="task", task="viec-1")
    assert len(web.get("/api/room").json()["messages"]) == 1
    env_path.write_text(env_path.read_text(encoding="utf-8") + "ADMIN_SHOW_HISTORY=false\n", encoding="utf-8")
    assert web.get("/api/room").json()["messages"] == []


def test_the_room_has_a_name_on_the_trace_page(web, tmp_path, env_path):  # noqa: F811
    settings = AdminContext(env_path, tmp_path).settings()
    hut = settings.huts_dir / "agents-room"
    hut.mkdir(parents=True)
    (hut / "gemini_trace_30-12-2026.jsonl").write_text("{}\n", encoding="utf-8")
    assert [c["label"] for c in web.get("/api/trace").json()["chats"]] == ["Nhóm agent"]


# ---------- đời sống riêng ----------


def test_life_needs_the_token(client):  # noqa: F811
    for method, path in (("GET", "life"), ("PUT", "keys"), ("POST", "keys/check"), ("POST", "schedule"), ("PATCH", "schedule/dream"),
                         ("DELETE", "schedule/x"), ("POST", "schedule/dream/run"), ("DELETE", "memory/x"), ("PUT", "growth"), ("POST", "growth/restore")):
        assert client.request(method, f"/api/agents/mira/{path}").status_code == 401, path


def test_a_private_key_goes_in_but_never_comes_out(web, tmp_path, env_path, monkeypatch):  # noqa: F811
    from pylos.management.owner.admin_web import agent_life_api
    settings = AdminContext(env_path, tmp_path).settings()
    assert web.post("/api/agents/mira/keys/check").status_code == 400
    reply = web.put("/api/agents/mira/keys", json={"service": "gemini", "value": " test-key-of-mira "})
    assert reply.json() == {"set": {"gemini": True, "tavily": False}}
    assert "test-key-of-mira" in settings.agent_keys_file.read_text(encoding="utf-8")
    for path in ("/api/agents", "/api/agents/mira/life", "/api/agents/khoa/life", "/api/room"):
        assert "test-key" not in web.get(path).text
    assert {a["id"]: a["own_key"] for a in web.get("/api/agents").json()["agents"]} == {"pylos": False, "mira": True, "khoa": False}

    async def refuse(key, model):
        raise type("E", (Exception,), {"code": 400})(f"bad key {key}")
    monkeypatch.setattr(agent_life_api, "_ask_gemini", refuse)
    bad = web.post("/api/agents/mira/keys/check")
    assert bad.json()["ok"] is False and "test-key" not in bad.text
    for body in ({"service": "gemini", "value": "có dấu tiếng Việt"}, {"service": "aws", "value": "x" * 20}, {"service": "gemini"}, {}):
        assert web.put("/api/agents/mira/keys", json=body).status_code == 400
    assert web.delete("/api/agents/mira").status_code == 200
    assert "test-key" not in settings.agent_keys_file.read_text(encoding="utf-8")


def test_schedule_over_the_api(web, monkeypatch, tmp_path, env_path):  # noqa: F811
    job = web.post("/api/agents/mira/schedule", json={"title": "Đọc tin", "when": "9:30", "prompt": "đọc"}).json()["job"]
    rows = {j["id"]: j for j in web.get("/api/agents/mira/life").json()["schedule"]}
    assert len(rows) == 5 and rows[job["id"]]["text"] == "9:30 mỗi ngày" and rows[job["id"]]["next"]
    assert web.patch(f"/api/agents/mira/schedule/{job['id']}", json={"enabled": False}).json()["job"]["enabled"] is False
    assert web.patch("/api/agents/mira/schedule/dream", json={"when": "mỗi 1 phút"}).status_code == 400
    assert web.patch("/api/agents/mira/schedule/dream", json={"when": 5}).status_code == 400
    assert web.patch("/api/agents/mira/schedule/none", json={"enabled": True}).status_code == 404
    assert web.delete("/api/agents/mira/schedule/dream").status_code == 400
    assert web.post("/api/agents/mira/schedule/dream/run").status_code == 400  # bot chưa chạy
    monkeypatch.setattr(bot_process, "is_running", lambda *_: True)
    assert web.post("/api/agents/mira/schedule/dream/run").status_code == 200
    settings = AdminContext(env_path, tmp_path).settings()
    assert (settings.system_dir / "agent_job_mira__dream.request").exists()
    web.patch("/api/agents/mira", json={"autonomy": False})
    assert web.post("/api/agents/mira/schedule/dream/run").status_code == 400
    assert web.delete(f"/api/agents/mira/schedule/{job['id']}").status_code == 200


def test_growth_and_memory_belong_to_the_owner_too(web, tmp_path, env_path):  # noqa: F811
    from pylos.lobby.dispatch.registry.agent_registry import AgentRegistry
    from pylos.lobby.office.growth.apartment_store import Apartment
    home = Apartment(AgentRegistry(AdminContext(env_path, tmp_path).settings()).apartment("mira"))
    home.save_growth(["Hay kể chuyện biển"], by="self", reason="thử")
    note = home.note("Điều cần quên đi")
    assert web.put("/api/agents/mira/growth", json={"lines": [" Mới  tinh ", ""]}).json() == {"lines": ["Mới tinh"], "version": 2}
    assert web.put("/api/agents/mira/growth", json={"lines": ["Mới tinh"]}).json()["version"] == 2
    assert web.post("/api/agents/mira/growth/restore", json={"v": 1}).json() == {"lines": ["Hay kể chuyện biển"], "version": 3}
    assert web.post("/api/agents/mira/growth/restore", json={"v": 9}).status_code == 404
    assert web.put("/api/agents/mira/growth", json={"lines": ["x" * 500]}).status_code == 400
    life = web.get("/api/agents/mira/life").json()
    assert life["growth"]["lines"] == ["Hay kể chuyện biển"] and [v["v"] for v in life["growth"]["versions"]] == [3, 2, 1]
    assert web.delete(f"/api/agents/mira/memory/{note['id']}").status_code == 200
    assert web.get("/api/agents/mira/life").json()["memory"]["short"] == []
    assert web.get("/api/agents/none/life").status_code == 404


def test_tokens_on_a_private_key_are_not_shown_as_shared(web, tmp_path, env_path):  # noqa: F811
    from pylos.lobby.dispatch.shared.userdata_paths import AGENTS_ROOM_STATE_FILE
    settings = AdminContext(env_path, tmp_path).settings()
    JsonObjectFile(settings.system_dir / AGENTS_ROOM_STATE_FILE).write(
        {"day": today_vn(), "used": {"mira": {"tokens": 900, "own": 800, "messages": 1}, "khoa": {"tokens": 5}}})
    assert web.get("/api/room").json()["state"]["tokens"] == 105
