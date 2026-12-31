from __future__ import annotations

from test_admin import AUTH, client, env_path  # noqa: F401 - fixture dùng chung

from pylos.lobby.office.projects.repo import Projects
from pylos.management.owner.admin_web.admin_web_server import AdminContext


def test_owner_creates_views_and_previews_a_project(client, env_path, tmp_path):  # noqa: F811
    assert client.get("/api/projects").status_code == 401
    made = client.post("/api/projects", headers=AUTH, json={"name": "Trang Web", "brief": "x"}).json()["project"]
    assert made["id"] == "trang-web" and client.patch("/api/projects/trang-web", headers=AUTH, json={"active": True}).json()["project"]["active"]
    assert client.post("/api/projects/trang-web/preview", headers=AUTH, json={}).status_code == 400
    Projects(AdminContext(env_path, tmp_path).settings()).write("trang-web", "khoa/a", "index.html", "<h1>hi", "m", "Khoa", "khoa")
    assert client.get("/api/projects/trang-web/diff?branch=khoa/a", headers=AUTH).json()["text"].count("+<h1>hi") == 1
    assert client.post("/api/projects/trang-web/merge", headers=AUTH, json={"branch": "khoa/a"}).json()["ok"]
    url = client.post("/api/projects/trang-web/preview", headers=AUTH, json={}).json()["url"]
    page = client.get(url)
    assert page.text == "<h1>hi" and page.headers["content-security-policy"].startswith("sandbox allow-scripts ")
    assert "allow-same-origin" not in page.headers["content-security-policy"]
    assert client.get("/preview/sai/").status_code == 404 and client.get(url + ".git/config").status_code == 404
    assert client.get("/api/projects/trang-web/zip", headers=AUTH).content[:2] == b"PK"
    assert client.get("/api/projects/khong-co", headers=AUTH).status_code == 400
