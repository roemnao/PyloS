from __future__ import annotations

import subprocess

import pytest

from pylos.lobby.dispatch.updater import auto_update


def git(cwd, *args):
    # utf-8 rõ ràng: trên Windows text=True dùng bảng mã cũ, tên commit tiếng Việt làm luồng đọc chết và stdout là None.
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


@pytest.fixture
def repos(tmp_path, monkeypatch):
    """origin (bare) + bản ở máy người dùng + một bản khác để đẩy code mới lên origin."""
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    dev = tmp_path / "dev"
    git(tmp_path, "clone", str(origin), str(dev))
    for repo in (dev,):
        git(repo, "config", "user.email", "t@t")
        git(repo, "config", "user.name", "t")
    (dev / "README.md").write_text("v1\n", encoding="utf-8")
    git(dev, "add", ".")
    git(dev, "commit", "-m", "đầu tiên")
    git(dev, "push", "origin", "HEAD:main")
    local = tmp_path / "local"
    git(tmp_path, "clone", str(origin), str(local))
    monkeypatch.setattr(auto_update, "PROJECT_ROOT", local)
    monkeypatch.setattr(auto_update, "is_frozen", lambda: False)
    return dev, local


def push_change(dev, name, text, message):
    (dev / name).write_text(text, encoding="utf-8")
    git(dev, "add", ".")
    git(dev, "commit", "-m", message)
    git(dev, "push", "origin", "HEAD:main")


def test_pending_then_update_pulls_new_commits(repos, monkeypatch):
    dev, local = repos
    assert auto_update.pending_commits() == 0
    assert not auto_update.update().changed

    push_change(dev, "README.md", "v2\n", "Sửa README")
    push_change(dev, "a.txt", "x\n", "Thêm a")
    assert auto_update.pending_commits() == 2

    pip_calls = []
    monkeypatch.setattr(auto_update, "_run", lambda *a, **k: pip_calls.append(a) if "pip" in a else updater_run(*a, **k))
    result = auto_update.update()
    assert result.changed and "2 thay đổi" in result.message and "• Sửa README" in result.message
    assert (local / "README.md").read_text(encoding="utf-8") == "v2\n"
    assert pip_calls == []  # pyproject.toml không đổi thì không cài lại thư viện

    push_change(dev, "pyproject.toml", "[project]\n", "Đổi thư viện")
    auto_update.update()
    assert pip_calls and pip_calls[0][1:4] == ("-m", "pip", "install")


updater_run = auto_update._run


def test_local_changes_conflict_is_reported(repos):
    dev, local = repos
    push_change(dev, "README.md", "v2\n", "Sửa README")
    (local / "README.md").write_text("sửa tay\n", encoding="utf-8")
    with pytest.raises(auto_update.UpdateError):
        auto_update.update()


def push_map(dev, text, message):
    folder = dev / auto_update.MAP_DIR
    folder.mkdir(parents=True, exist_ok=True)
    for name in ("graph.json", "manifest.json", "city.md"):
        (folder / name).write_text(f"{name} {text}\n", encoding="utf-8")
    git(dev, "add", ".")
    git(dev, "commit", "-m", message)
    git(dev, "push", "origin", "HEAD:main")


def test_a_redrawn_map_does_not_block_updates(repos):
    dev, local = repos
    push_map(dev, "v1", "Bản đồ")
    auto_update.update()
    atlas = local / auto_update.MAP_DIR
    (atlas / "graph.json").write_text("graphify vẽ lại\n", encoding="utf-8")
    (atlas / "manifest.json").unlink()
    git(local, "add", ".")  # đã stage cũng không kẹt
    (local / "README.md").write_text("sửa tay\n", encoding="utf-8")
    assert not auto_update.update().changed
    assert (atlas / "graph.json").read_text(encoding="utf-8") == "graphify vẽ lại\n"  # chưa có code mới: để yên

    push_map(dev, "v2", "Bản đồ mới")
    assert auto_update.update().changed
    assert (atlas / "graph.json").read_text(encoding="utf-8") == "graph.json v2\n" and (atlas / "manifest.json").is_file()
    assert (local / "README.md").read_text(encoding="utf-8") == "sửa tay\n"  # file khác không bị đụng tới


def test_handwritten_map_files_are_never_dropped(repos):
    dev, local = repos
    push_map(dev, "v1", "Bản đồ")
    auto_update.update()
    city = local / auto_update.MAP_DIR / "city.md"
    city.write_text("chủ viết\n", encoding="utf-8")
    push_map(dev, "v2", "Bản đồ mới")
    with pytest.raises(auto_update.UpdateError):
        auto_update.update()
    assert city.read_text(encoding="utf-8") == "chủ viết\n"


def test_a_redrawn_map_does_not_block_rollback_and_resume(repos, tmp_path):
    dev, local = repos
    push_map(dev, "v1", "Bản đồ")
    auto_update.update()
    system = tmp_path / "system"
    good = auto_update.mark_good(system)
    push_map(dev, "v2", "Hỏng")
    auto_update.update()
    graph = local / auto_update.MAP_DIR / "graph.json"
    graph.write_text("vẽ lại\n", encoding="utf-8")
    assert auto_update.rollback(system).new == good
    graph.write_text("vẽ lại lần nữa\n", encoding="utf-8")
    assert auto_update.resume(system).changed
    assert graph.read_text(encoding="utf-8") == "graph.json v2\n"


def test_unavailable_for_exe_and_non_git(tmp_path, monkeypatch):
    monkeypatch.setattr(auto_update, "is_frozen", lambda: True)
    assert "exe" in auto_update.unavailable_reason()
    monkeypatch.setattr(auto_update, "is_frozen", lambda: False)
    monkeypatch.setattr(auto_update, "PROJECT_ROOT", tmp_path)
    assert "git" in auto_update.unavailable_reason()
    with pytest.raises(auto_update.UpdateError):
        auto_update.update()


# ---------- mốc bản tốt và quay về ----------


def test_mark_good_then_rollback_holds_vps_at_good_commit(repos, tmp_path):
    dev, local = repos
    system = tmp_path / "system"
    good = auto_update.mark_good(system)
    assert good == git(local, "rev-parse", "HEAD") and auto_update.last_good(system) == good

    push_change(dev, "README.md", "hỏng\n", "Commit hỏng")
    auto_update.update()
    assert (local / "README.md").read_text(encoding="utf-8") == "hỏng\n"

    result = auto_update.rollback(system)
    assert result.changed and result.new == good
    assert (local / "README.md").read_text(encoding="utf-8") == "v1\n"
    assert git(local, "branch", "--show-current") == auto_update.HOLD_BRANCH
    assert auto_update.hold_state(system)["branch"] == "main"

    # pylos-update trên VPS làm `git merge --ff-only origin/<nhánh>`: nhánh giữ không có bản trên origin nên không áp dụng được.
    with pytest.raises(subprocess.CalledProcessError):
        git(local, "merge", "--ff-only", "-q", f"origin/{auto_update.HOLD_BRANCH}")
    assert (local / "README.md").read_text(encoding="utf-8") == "v1\n"
    with pytest.raises(auto_update.UpdateError, match="rollback --resume"):
        auto_update.update()

    resumed = auto_update.resume(system)
    assert resumed.changed and git(local, "branch", "--show-current") == "main"
    assert (local / "README.md").read_text(encoding="utf-8") == "hỏng\n"  # nhận lại code mới nhất
    assert auto_update.hold_state(system) is None


def test_rollback_without_good_marker_or_when_already_good(repos, tmp_path):
    _, local = repos
    system = tmp_path / "system"
    with pytest.raises(auto_update.UpdateError, match="Chưa có mốc bản tốt"):
        auto_update.rollback(system)
    auto_update.mark_good(system)
    assert not auto_update.rollback(system).changed
    assert not auto_update.resume(system).changed


def test_install_libs_falls_back_to_uv_when_the_venv_has_no_pip(monkeypatch):
    calls = []

    def fake_run(*args, **kwargs):
        calls.append(args)
        if "pip" in args[1:3] and args[1] == "-m":
            raise auto_update.UpdateError("/opt/pylos/.venv/bin/python: No module named pip")
        return ""

    monkeypatch.setattr(auto_update, "_run", fake_run)
    monkeypatch.setattr(auto_update, "_find_uv", lambda: "/usr/local/bin/uv")
    auto_update.install_libs()
    assert calls[0][1:4] == ("-m", "pip", "install")
    assert calls[1][:3] == ("/usr/local/bin/uv", "pip", "install") and "--python" in calls[1]


def test_install_libs_explains_when_nothing_can_install(monkeypatch):
    def fake_run(*args, **kwargs):
        raise auto_update.UpdateError("No module named pip" if "pip" in args else "ensurepip lỗi")

    monkeypatch.setattr(auto_update, "_run", fake_run)
    monkeypatch.setattr(auto_update, "_find_uv", lambda: None)
    try:
        auto_update.install_libs()
    except auto_update.UpdateError as exc:
        assert "uv pip install" in str(exc)
    else:
        raise AssertionError("phải báo lỗi")


def test_a_locally_edited_file_is_named_when_it_blocks_the_update(repos):
    dev, local = repos
    push_change(dev, "README.md", "v2\n", "Sửa README")
    (local / "README.md").write_text("bản của chủ\n", encoding="utf-8")
    with pytest.raises(auto_update.UpdateError, match="README.md"):
        auto_update.update()
    assert (local / "README.md").read_text(encoding="utf-8") == "bản của chủ\n"
