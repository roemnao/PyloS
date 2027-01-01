"""Dự án của các agent: kho git, luật duyệt chéo, gói chuyển máy, GitHub giả."""

from __future__ import annotations

import subprocess
import zipfile

import httpx
import pytest

from conftest import make_settings
from pylos.lobby.dispatch.handover import handover
from pylos.lobby.dispatch.registry.agent_registry import DEFAULT_AGENTS
from pylos.lobby.office.agent_tools import ToolContext, ToolRegistry, discover
from pylos.lobby.office.projects import agent_kit, github
from pylos.lobby.office.projects.repo import MAIN, ProjectError, Projects, check_path

PYLOS, MIRA, KHOA = DEFAULT_AGENTS


@pytest.fixture
def settings(tmp_path):
    return make_settings(tmp_path / "a", GITHUB_PROJECTS_TOKEN="ghp_secret_token")


@pytest.fixture
def store(settings):
    s = Projects(settings)
    s.create("Game Rắn", "Rắn săn mồi")
    return s


def put(store, path, text, branch="khoa/viec", who=KHOA):
    return store.write("game-ran", branch, path, text, "ghi", who.name, who.id)


@pytest.mark.parametrize("bad", ["../x.js", "/etc/x.txt", ".git/config", "a/.git/x.txt", ".github/workflows/a.yml", "a//b.js", "x.exe", "", "con.txt", "a:b.js"])
def test_bad_paths_are_refused(bad):
    with pytest.raises(ProjectError):
        check_path(bad)


def test_work_happens_on_a_branch_and_main_stays_on_disk(store, settings):
    assert put(store, "js/game.js", "let a = 1;\n")["commit"]
    folder = settings.projects_dir / "game-ran"
    assert not (folder / "js").exists() and store.read("game-ran", "js/game.js", "khoa/viec") == "let a = 1;\n"
    with pytest.raises(ProjectError):
        put(store, "a.js", "x", branch=MAIN)
    with pytest.raises(ProjectError, match="không tự duyệt"):
        store.merge("game-ran", "khoa/viec", "Khoa", "khoa", reviewer=True)
    assert "+let a = 1;" in store.diff("game-ran", "khoa/viec")
    store.merge("game-ran", "khoa/viec", "Mira", "mira", reviewer=True)
    assert (folder / "js" / "game.js").read_text() == "let a = 1;\n"
    assert not store.exists("game-ran", "khoa/viec")


def test_conflict_leaves_main_untouched(store):
    put(store, "a.txt", "một\n", "khoa/a")
    put(store, "a.txt", "hai\n", "mira/b", MIRA)
    store.merge("game-ran", "khoa/a", "Chủ", "owner")
    with pytest.raises(ProjectError, match="a.txt"):
        store.merge("game-ran", "mira/b", "Chủ", "owner")
    assert store.read("game-ran", "a.txt") == "một\n"
    assert put(store, "b.txt", "tiếp\n", "khoa/c")["ok"]


def test_hand_edits_by_the_owner_are_kept(store, settings):
    (settings.projects_dir / "game-ran" / "ghi-chu.md").write_text("chủ viết", encoding="utf-8")
    put(store, "a.txt", "x")
    assert store.read("game-ran", "ghi-chu.md") == "chủ viết"


def test_replace_docx_and_restore(store):
    put(store, "a.js", "x = 1; y = 1;")
    with pytest.raises(ProjectError, match="2 chỗ"):
        store.replace("game-ran", "khoa/viec", "a.js", "= 1", "= 2", "", "Khoa", "khoa")
    store.replace("game-ran", "khoa/viec", "a.js", "x = 1", "x = 2", "sửa", "Khoa", "khoa")
    put(store, "mo-ta.docx", "# Tiêu đề\n\nNội dung")
    assert "Tiêu đề" in store.read("game-ran", "mo-ta.docx", "khoa/viec")
    first = store.log("game-ran")[0]["sha"]
    store.merge("game-ran", "khoa/viec", "Chủ", "owner")
    store.restore("game-ran", first)
    assert [f["path"] for f in store.files("game-ran")] == ["README.md"]


def test_repo_content_cannot_run_commands(store, settings, tmp_path):
    hook = settings.projects_dir / "game-ran" / ".git" / "hooks" / "pre-commit"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f"#!/bin/sh\ntouch {tmp_path}/owned\n")
    hook.chmod(0o755)
    put(store, "a.txt", "x")
    assert not (tmp_path / "owned").exists()


async def test_tools_only_exist_while_a_project_is_active(store, settings):
    assert agent_kit.tools(settings, KHOA) == [] and agent_kit.note(settings, KHOA) == ""
    assert not [n for n in discover().names() if n.startswith("du_an_")]  # người dùng Zalo không bao giờ thấy
    store.update("game-ran", active=True)
    kit, ctx = ToolRegistry(agent_kit.tools(settings, KHOA)), ToolContext("agents-room", "khoa", "Khoa", False)
    done = await kit.call("project_write", {"branch": "khoa/x", "file": "index.html", "content": "<p>chào", "message": "trang đầu"}, ctx)
    assert done["ok"] and "error" in await kit.call("project_merge", {"branch": "khoa/x"}, ctx)
    assert (await kit.call("project_read", {"file": "index.html", "branch": "khoa/x"}, ctx))["content"] == "<p>chào"
    store.update("game-ran", active=False)
    assert "error" in await kit.call("project_write", {"branch": "khoa/x", "file": "a.txt", "content": "x"}, ctx)


def test_projects_travel_with_the_bot(store, settings, tmp_path, monkeypatch):
    monkeypatch.setattr(handover.bot_process, "is_running", lambda *a: False)
    put(store, "a.txt", "x")
    bundle = tmp_path / "b.zip"
    handover.export_bundle(settings, bundle)
    names = zipfile.ZipFile(bundle).namelist()
    assert "projects/game-ran/README.md" in names and not [n for n in names if n.endswith(".git/config") or "/hooks/" in n]
    there = make_settings(tmp_path / "b")
    Projects(there).create("Bỏ đi", "")
    handover.import_bundle(there, bundle)
    handover.import_bundle(there, bundle)  # chạy lại vẫn an toàn
    moved = Projects(there)
    assert [p["id"] for p in moved.all()] == ["game-ran"] and moved.read("game-ran", "a.txt", "khoa/viec") == "x"
    moved.write("game-ran", "mira/tiep", "b.txt", "y", "tiếp", "Mira", "mira")
    moved.merge("game-ran", "khoa/viec", "Mira", "mira", reviewer=True)
    for bad in ("projects/game-ran/.git/config", "projects/game-ran/.git/hooks/pre-commit", "projects/x/a/.git/HEAD", "projects/../a", "projects/x/.GIT/config"):
        assert handover._target(there, bad) is None, bad


def test_github_pushes_branches_and_opens_a_pull_request(store, settings, tmp_path, monkeypatch):
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    monkeypatch.setattr(github, "remote_url", lambda repo: str(remote))
    seen = []

    def handle(request):
        seen.append((request.method, request.url.path))
        return httpx.Response(200, json=[]) if request.method == "GET" else httpx.Response(201, json={"html_url": "https://github.com/a/b/pull/1"})

    monkeypatch.setattr(github, "transport", httpx.MockTransport(handle))
    with pytest.raises(ProjectError):
        store.update("game-ran", github="roemnao/PyloS")
    store.update("game-ran", github="https://github.com/a/b.git", active=True)
    assert store.get("game-ran")["github"] == "a/b"
    assert "project_merge" not in [t.name for t in agent_kit.tools(settings, KHOA)]  # chủ gộp trên GitHub
    put(store, "a.txt", "x")
    with pytest.raises(ProjectError, match="Đồng bộ"):
        github.open_pr(store, "game-ran", "khoa/viec", "t", "b", "Khoa")
    github.sync(store, "game-ran", push=True)
    assert github.open_pr(store, "game-ran", "khoa/viec", "t", "b", "Khoa")["pull_request"].endswith("/1")
    assert seen == [("GET", "/repos/a/b/pulls"), ("POST", "/repos/a/b/pulls")]
    subprocess.run(["git", "--git-dir", str(remote), "update-ref", "refs/heads/main", "refs/heads/khoa/viec"], check=True)
    assert "Đã lấy" in github.sync(store, "game-ran")["message"] and store.read("game-ran", "a.txt") == "x"
    assert "ghp_secret_token" not in (settings.projects_dir / "game-ran" / ".git" / "config").read_text()
