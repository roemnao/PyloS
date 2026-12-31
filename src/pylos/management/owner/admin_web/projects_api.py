"""API trang Dự án: xem file, lịch sử, gộp nhánh, tải zip, nối GitHub và chạy thử trang web của dự án.

Chạy thử (/preview/<vé>/<file>) mở ở tab riêng, tab đó không gửi được mã truy cập nên dùng vé ngẫu nhiên, sống một giờ và chỉ đọc
được đúng một nhánh của một dự án. CSP `sandbox` đặt trang vào nguồn gốc rỗng: code của agent không đọc được phiên đăng nhập
của trang quản lý, và không gọi được ra mạng ngoài."""

from __future__ import annotations

import mimetypes
import secrets
import time
from typing import Any

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from pylos.lobby.office.projects import github
from pylos.lobby.office.projects.repo import MAIN, ProjectError, Projects

TICKET_SECONDS = 3600
TYPES = {".js": "text/javascript", ".mjs": "text/javascript", ".html": "text/html", ".htm": "text/html", ".css": "text/css",
         ".json": "application/json", ".svg": "image/svg+xml"}


def register(app: FastAPI, ctx: Any) -> None:
    """`ctx`: AdminContext (đọc lại settings ở mỗi yêu cầu)."""
    tickets: dict[str, tuple[str, str, float]] = {}  # vé -> (dự án, nhánh, hết hạn)

    def store() -> Projects:
        return Projects(ctx.settings())

    @app.exception_handler(ProjectError)
    async def project_error(request: Request, exc: ProjectError) -> JSONResponse:
        return JSONResponse({"error": str(exc)}, status_code=400)

    def field(body: dict[str, Any], name: str, kind: type = str) -> Any:
        value = body.get(name)
        if value is not None and type(value) is not kind:
            raise HTTPException(400, f"Trường {name} không hợp lệ")
        return value

    @app.get("/api/projects")
    def list_projects() -> dict[str, Any]:
        s = store()
        return {"projects": s.all(), "github_ready": bool(s.settings.github_projects_token)}

    @app.post("/api/projects")
    def create_project(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return {"project": store().create(field(body, "name") or "", field(body, "brief") or "")}

    @app.patch("/api/projects/{project}")
    def update_project(project: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return {"project": store().update(project, active=field(body, "active", bool), brief=field(body, "brief"), github=field(body, "github"))}

    @app.get("/api/projects/{project}")
    def read_project(project: str, branch: str = MAIN) -> dict[str, Any]:
        s = store()
        info = s.get(project)
        if not s.exists(project, branch):  # nhánh vừa được gộp
            branch = MAIN
        return {"project": info, "branch": branch, "branches": s.branches(project), "files": s.files(project, branch), "log": s.log(project, branch)}

    @app.get("/api/projects/{project}/file")
    def read_file(project: str, path: str, branch: str = MAIN) -> dict[str, Any]:
        s = store()
        s.get(project)
        return {"path": path, "text": s.read(project, path, branch)}

    @app.get("/api/projects/{project}/diff")
    def read_diff(project: str, branch: str) -> dict[str, Any]:
        s = store()
        s.get(project)
        return {"text": s.diff(project, branch)}

    @app.post("/api/projects/{project}/merge")
    def merge(project: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        s = store()
        if s.get(project)["github"]:
            raise ProjectError("Dự án đã nối GitHub: gộp pull request trên GitHub rồi bấm Đồng bộ.")
        return s.merge(project, field(body, "branch") or "", "Chủ", "owner")

    @app.post("/api/projects/{project}/restore")
    def restore(project: str, body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return store().restore(project, field(body, "sha") or "")

    @app.post("/api/projects/{project}/sync")
    def sync(project: str) -> dict[str, Any]:
        return github.sync(store(), project, push=True)

    @app.get("/api/projects/{project}/zip")
    def download(project: str, branch: str = MAIN) -> Response:
        return Response(store().archive(project, branch), media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="{project}.zip"'})

    @app.post("/api/projects/{project}/preview")
    def preview_ticket(project: str, body: dict[str, Any] = Body(default={})) -> dict[str, Any]:
        s, branch = store(), field(body, "branch") or MAIN
        s.get(project)
        if not any(f["path"] == "index.html" for f in s.files(project, branch)):
            raise ProjectError("Nhánh này chưa có index.html ở thư mục gốc nên chưa chạy thử được.")
        now = time.time()
        for old in [k for k, v in tickets.items() if v[2] < now]:
            del tickets[old]
        ticket = secrets.token_urlsafe(24)
        tickets[ticket] = (project, branch, now + TICKET_SECONDS)
        # Điều khiển VPS từ ứng dụng ở máy khác: tab mới phải mở thẳng địa chỉ của VPS.
        return {"url": f"{ctx.settings().admin_public_url.rstrip('/')}/preview/{ticket}/"}

    @app.get("/preview/{ticket}/{path:path}", include_in_schema=False)
    def preview(ticket: str, path: str, request: Request) -> Response:
        project, branch, until = tickets.get(ticket, ("", "", 0.0))
        if until < time.time():
            return Response("Vé chạy thử đã hết hạn. Bấm Chạy thử lại.", 404, media_type="text/plain; charset=utf-8")
        path = path or "index.html"
        try:
            data = store().raw(project, path, branch)
        except ProjectError:
            return Response("Không có file này.", 404, media_type="text/plain; charset=utf-8")
        suffix = "." + path.rsplit(".", 1)[-1].lower()
        kind = TYPES.get(suffix) or mimetypes.guess_type(path)[0] or "text/plain"
        if kind.startswith("text/") or kind == "application/json":
            kind += "; charset=utf-8"
        # Nguồn chỉ là thư mục của đúng vé này. Sau nginx thì trình duyệt thấy https nên ghi cả hai.
        host = request.headers.get("host", "")
        own = f"http://{host}/preview/{ticket}/ https://{host}/preview/{ticket}/"
        csp = (f"sandbox allow-scripts allow-pointer-lock allow-modals; default-src 'none'; script-src {own} 'unsafe-inline' 'unsafe-eval' blob:; "
               f"style-src {own} 'unsafe-inline'; img-src {own} data: blob:; font-src {own} data:; media-src {own} data: blob:; "
               f"connect-src {own}; worker-src blob:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        return Response(data, media_type=kind, headers={"Content-Security-Policy": csp, "Access-Control-Allow-Origin": "*"})
