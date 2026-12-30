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
    made = web.post("/api/agents", json={"name": "Na", "role": "viết lách", "tools": ["tim_web", "ghi_khai_niem"]}).json()["agent"]
    assert made["id"] == "na" and made["tools"] == ["tim_web"]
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
    live = {"status": "running", "day": today_vn(), "speaking": "mira", "used": {"mira": {"tokens": 7, "messages": 1}},
            "pending": [{"agent": "khoa", "due": 1}]}
    file.write(live)
    state = web.get("/api/room").json()["state"]
    assert (state["status"], state["speaking"], state["pending"], state["tokens"]) == ("stopped", "", [], 7)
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
