"""Nối dự án với GitHub bằng khoá riêng GITHUB_PROJECTS_TOKEN. Chủ chọn kho cho từng dự án; agent chỉ đẩy nhánh việc và mở pull
request, không đẩy thẳng lên main và không gộp trên GitHub. Khoá đi qua biến môi trường của git, không nằm trong lệnh hay .git/config."""

from __future__ import annotations

import base64
from typing import Any

import httpx

from pylos.lobby.office.projects.repo import MAIN, ProjectError, Projects, check_branch

API = "https://api.github.com"
REMOTE_MAIN = "refs/remotes/github/main"
transport: httpx.BaseTransport | None = None  # test thay bằng httpx.MockTransport


def _access(store: Projects, project: str) -> tuple[str, str]:
    repo, token = store.get(project)["github"], store.settings.github_projects_token
    if not repo:
        raise ProjectError("Dự án này chưa nối với kho GitHub nào (chủ nối ở trang Dự án).")
    if not token:
        raise ProjectError("Chưa có khoá GitHub (GITHUB_PROJECTS_TOKEN ở trang Cài đặt).")
    return repo, token


def _auth(token: str) -> dict[str, str]:
    basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    return {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
            "GIT_CONFIG_VALUE_0": f"Authorization: Basic {basic}"}


def remote_url(repo: str) -> str:
    return f"https://github.com/{repo}.git"


def sync(store: Projects, project: str, *, push: bool = False) -> dict[str, Any]:
    """Lấy main mới từ GitHub về. `push` (chỉ chủ): đẩy main ở đây lên khi GitHub chưa có hoặc đang cũ hơn."""
    repo, token = _access(store, project)
    env, url = _auth(token), remote_url(repo)
    with store._writing(project):
        heads = store._git(project, "ls-remote", "--heads", url, f"refs/heads/{MAIN}", env=env)
        if heads.strip():
            store._git(project, "fetch", "-q", "--no-tags", url, f"+refs/heads/{MAIN}:{REMOTE_MAIN}", env=env)
            if store._run(project, "merge-base", "--is-ancestor", MAIN, REMOTE_MAIN).returncode == 0:
                before = store._text(project, "rev-parse", MAIN)
                store._git(project, "merge", "-q", "--ff-only", REMOTE_MAIN)
                new = before != store._text(project, "rev-parse", MAIN)
                return {"ok": True, "message": "Đã lấy bản mới từ GitHub về." if new else "Hai bên đã giống nhau."}
            if store._run(project, "merge-base", "--is-ancestor", REMOTE_MAIN, MAIN).returncode:
                raise ProjectError("main ở đây và trên GitHub đã rẽ hai hướng, không tự ghép được. Nếu mới nối, hãy dùng một kho GitHub trống.")
        if not push:
            raise ProjectError("main trên GitHub đang trống hoặc cũ hơn ở đây. Chủ cần bấm Đồng bộ ở trang Dự án trước.")
        store._git(project, "push", "-q", url, f"refs/heads/{MAIN}:refs/heads/{MAIN}", env=env)
        return {"ok": True, "message": "Đã đẩy main lên GitHub."}


def open_pr(store: Projects, project: str, branch: str, title: str, body: str, name: str) -> dict[str, Any]:
    """Đẩy một nhánh việc lên GitHub rồi mở pull request; đã có pull request thì chỉ cập nhật nhánh."""
    branch = check_branch(branch)
    repo, token = _access(store, project)
    ref = store._need(project, branch)
    sync(store, project)
    with store._writing(project):
        store._git(project, "push", "-q", remote_url(repo), f"{ref}:{ref}", env=_auth(token))
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "pylos-projects"}
    try:
        with httpx.Client(base_url=API, headers=headers, timeout=30, transport=transport) as client:
            opened = client.get(f"/repos/{repo}/pulls", params={"head": f"{repo.split('/')[0]}:{branch}", "base": MAIN, "state": "open"})
            if opened.status_code == 200 and opened.json():
                return {"ok": True, "pull_request": opened.json()[0]["html_url"], "ghi_chu": "Đã có pull request, vừa cập nhật nhánh."}
            made = client.post(f"/repos/{repo}/pulls", json={
                "title": " ".join(title.split())[:120] or branch, "head": branch, "base": MAIN, "body": f"{body.strip()[:4000]}\n\nNgười làm: {name} (agent của PyloS)"})
    except httpx.HTTPError as exc:
        raise ProjectError(f"Đã đẩy nhánh nhưng không gọi được GitHub: {type(exc).__name__}") from None
    if made.status_code != 201:
        raise ProjectError(f"Đã đẩy nhánh nhưng GitHub không mở pull request (HTTP {made.status_code}). Khoá cần quyền Pull requests: write.")
    return {"ok": True, "pull_request": made.json()["html_url"]}


__all__ = ["open_pr", "sync"]
