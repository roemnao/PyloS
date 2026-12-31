"""Kho dự án: gate/fence/projects/<mã>/ là một kho git thật, chủ mở thư mục ra là thấy bản `main`.

  projects/projects.txt      sổ dự án: tên, yêu cầu, kho GitHub, dự án đang làm (JSON)
  projects/<mã>/             file của dự án (nhánh main) và .git

Mỗi lần ghi file là một commit trên một nhánh việc, rồi thư mục trở về `main`: nhiều agent cùng làm không giẫm lên nhau.
Bot và trang quản lý là hai tiến trình nên mọi thao tác ghi đều giữ khoá file của dự án đó.
Git chạy với cấu hình cố định (không hook, không cấu hình của máy, không symlink): nội dung dự án không chạy được gì trên máy này.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import Any, Iterator

from pylos.gate.fence.speech_limit.text_fold import fold
from pylos.gate.side_gate.vps import bot_process
from pylos.lobby.dispatch.clock.vietnam_time import now_ms
from pylos.lobby.dispatch.lifecycle.process_lock import AlreadyRunning, InstanceLock
from pylos.lobby.dispatch.shared.config import Settings
from pylos.lobby.dispatch.shared.text_files import JsonObjectFile
from pylos.lobby.office.documents import editor, reader, writer
from pylos.lobby.office.documents.files import DocError

MAIN = "main"
BOOK = "projects.txt"
TEXT_TYPES = (".md", ".txt", ".html", ".htm", ".css", ".js", ".mjs", ".jsx", ".ts", ".tsx", ".json", ".c", ".h", ".cpp", ".hpp",
              ".cs", ".py", ".java", ".kt", ".go", ".rs", ".php", ".rb", ".lua", ".sh", ".bat", ".sql", ".xml", ".svg", ".csv",
              ".yml", ".yaml", ".toml", ".ini", ".glsl")
TEXT_NAMES = (".gitignore", "Makefile", "LICENSE")
MAX_CHARS = 200_000  # một file
MAX_FILES = 500
MAX_BYTES = 100 * 1024 * 1024  # một dự án, kể cả lịch sử git
MAX_PROJECTS = 50
LOCK_WAIT = 30.0
GIT_TIMEOUT = 60
_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
_BRANCH = re.compile(r"[a-z0-9][a-z0-9_-]*(/[a-z0-9][a-z0-9_-]*)*")
_SEGMENT = re.compile(r"[\w][\w .+()-]*")
_SHA = re.compile(r"[0-9a-f]{7,40}")
_GITHUB = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}")
_DEVICE = re.compile(r"(con|nul|prn|aux|com\d|lpt\d)", re.I)


class ProjectError(Exception):
    """Thông báo đã sẵn sàng để hiện cho chủ hoặc trả về cho model."""


def check_path(name: str) -> str:
    """Tên file trong dự án, dạng a/b/c.js. Chặn đường dẫn thoát ra ngoài, thư mục ẩn (.git, .github) và loại file lạ."""
    text = unicodedata.normalize("NFC", str(name or "").strip().replace("\\", "/")).removeprefix("./")
    parts = text.split("/")
    for index, part in enumerate(parts):
        last = index == len(parts) - 1
        if last and part in TEXT_NAMES:
            continue
        if not _SEGMENT.fullmatch(part) or part.endswith((" ", ".")) or _DEVICE.fullmatch(part.split(".")[0]) or len(part) > 80:
            raise ProjectError(f"Tên file không hợp lệ: {text or '(trống)'}. Dùng dạng thu_muc/ten.js, không bắt đầu bằng / hoặc dấu chấm.")
    if len(parts) > 6 or len(text) > 160:
        raise ProjectError("Đường dẫn file quá dài.")
    suffix = PurePosixPath(text).suffix.lower()
    if parts[-1] not in TEXT_NAMES and suffix not in (*TEXT_TYPES, ".docx"):
        raise ProjectError(f"Không ghi được loại file {suffix or '(không đuôi)'}. Được dùng: .docx {' '.join(TEXT_TYPES)}")
    return text


def check_branch(name: str) -> str:
    text = str(name or "").strip()
    if len(text) > 60 or not _BRANCH.fullmatch(text) or text == MAIN:
        raise ProjectError("Tên nhánh việc phải là chữ thường không dấu, ví dụ khoa/man-choi, và không được là main.")
    return text


def _env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return {**env, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}


class Projects:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.root = settings.projects_dir
        self._book = JsonObjectFile(self.root / BOOK)

    # ---------- sổ dự án ----------

    def _read(self) -> dict[str, Any]:
        data = self._book.read()
        items = data.get("projects")
        return {"active": str(data.get("active") or ""),
                "projects": {k: v for k, v in items.items() if _ID.fullmatch(k) and isinstance(v, dict)} if isinstance(items, dict) else {}}

    @contextmanager
    def _locked(self, name: str) -> Iterator[None]:
        lock = InstanceLock(self.settings.system_dir / f"project_{name}.lock")
        try:
            lock.acquire(LOCK_WAIT)
        except AlreadyRunning:
            raise ProjectError("Dự án đang bận, thử lại sau ít giây.") from None
        try:
            yield
        finally:
            lock.release()

    def all(self) -> list[dict[str, Any]]:
        data = self._read()
        rows = [{"id": k, "name": v.get("name") or k, "brief": v.get("brief") or "", "github": v.get("github") or "",
                 "created": int(v.get("created") or 0), "active": k == data["active"]} for k, v in data["projects"].items()]
        return sorted(rows, key=lambda r: -r["created"])

    def get(self, project: str) -> dict[str, Any]:
        found = next((p for p in self.all() if p["id"] == project), None)
        if found is None:
            raise ProjectError("Không có dự án này.")
        return found

    def active(self) -> dict[str, Any] | None:
        return next((p for p in self.all() if p["active"]), None)

    def create(self, name: str, brief: str) -> dict[str, Any]:
        name = " ".join(str(name or "").split())[:60]
        slug = re.sub(r"[^a-z0-9]+", "-", fold(name)).strip("-")[:32].strip("-")
        if not slug:
            raise ProjectError("Tên dự án phải có chữ hoặc số.")
        with self._locked("_book"):
            data = self._read()
            if len(data["projects"]) >= MAX_PROJECTS:
                raise ProjectError(f"Tối đa {MAX_PROJECTS} dự án.")
            project, n = slug, 2
            while project in data["projects"] or (self.root / project).exists():
                project, n = f"{slug}-{n}", n + 1
            brief = str(brief or "").strip()[:4000]
            folder = self.root / project
            folder.mkdir(parents=True)
            try:
                self._git(project, "init", "-q", "-b", MAIN)
                (folder / "README.md").write_text(f"# {name}\n\n{brief}\n", encoding="utf-8")
                self._commit(project, "Tạo dự án", "Chủ", "owner")
            except BaseException:
                shutil.rmtree(folder, ignore_errors=True)
                raise
            data["projects"][project] = {"name": name, "brief": brief, "github": "", "created": now_ms()}
            self._book.write(data)
        return self.get(project)

    def update(self, project: str, *, active: bool | None = None, brief: str | None = None, github: str | None = None) -> dict[str, Any]:
        with self._locked("_book"):
            data = self._read()
            if project not in data["projects"]:
                raise ProjectError("Không có dự án này.")
            if brief is not None:
                data["projects"][project]["brief"] = brief.strip()[:4000]
            if github is not None:
                github = github.strip().removeprefix("https://github.com/").removesuffix("/").removesuffix(".git")
                if github and not _GITHUB.fullmatch(github):
                    raise ProjectError("Kho GitHub ghi dạng tai-khoan/ten-kho.")
                if github.lower().endswith("/pylos"):
                    raise ProjectError("Không nối dự án vào kho của chính PyloS.")
                data["projects"][project]["github"] = github
            if active is not None:
                data["active"] = project if active else ("" if data["active"] == project else data["active"])
            self._book.write(data)
        return self.get(project)

    # ---------- git ----------

    def folder(self, project: str) -> Path:
        if not _ID.fullmatch(project or ""):
            raise ProjectError("Không có dự án này.")
        return self.root / project

    def _run(self, project: str, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[bytes]:
        fixed = ("core.hooksPath=" + os.devnull, "core.fsmonitor=false", "core.symlinks=false", "core.autocrlf=false",
                 "core.quotePath=false", "gc.autoDetach=false", "commit.gpgSign=false", "submodule.recurse=false")
        command = ["git", *(x for item in fixed for x in ("-c", item)), *args]
        try:
            return bot_process.run_hidden(command, cwd=self.folder(project), env={**_env(), **(env or {})}, timeout=GIT_TIMEOUT)
        except FileNotFoundError:
            raise ProjectError("Không thấy dự án, hoặc máy này chưa cài git.") from None
        except subprocess.TimeoutExpired:
            raise ProjectError("Git chạy quá lâu nên bị dừng.") from None

    def _git(self, project: str, *args: str, env: dict[str, str] | None = None) -> bytes:
        done = self._run(project, *args, env=env)
        if done.returncode:
            detail = (done.stderr or done.stdout).decode("utf-8", "replace").strip()[-400:]
            raise ProjectError(f"Git báo lỗi: {detail or args[0]}")
        return done.stdout

    def _text(self, project: str, *args: str) -> str:
        return self._git(project, *args).decode("utf-8", "replace")

    def _ref(self, branch: str) -> str:
        return f"refs/heads/{branch if branch == MAIN else check_branch(branch)}"

    def exists(self, project: str, branch: str) -> bool:
        return self._run(project, "rev-parse", "-q", "--verify", self._ref(branch)).returncode == 0

    def _need(self, project: str, branch: str) -> str:
        ref = self._ref(branch)
        if not self.exists(project, branch):
            raise ProjectError(f"Không có nhánh {branch}.")
        return ref

    def _commit(self, project: str, message: str, name: str, who: str) -> bool:
        """False nếu không có gì thay đổi."""
        self._git(project, "add", "-A")
        if self._run(project, "diff", "--cached", "--quiet").returncode == 0:
            return False
        self._git(project, "commit", "-q", "-m", message, env=self._identity(name, who))
        return True

    @staticmethod
    def _identity(name: str, who: str) -> dict[str, str]:
        mail = f"{who}@agents.pylos.invalid"
        return {"GIT_AUTHOR_NAME": name, "GIT_AUTHOR_EMAIL": mail, "GIT_COMMITTER_NAME": name, "GIT_COMMITTER_EMAIL": mail}

    @contextmanager
    def _writing(self, project: str) -> Iterator[Path]:
        """Giữ khoá, thư mục sạch và ở `main` lúc vào; luôn trở về `main` lúc ra. File chủ sửa tay trên đĩa được commit, không bị mất."""
        self.get(project)
        folder = self.folder(project)
        with self._locked(project):
            # Kho nhận từ máy khác không mang theo .git/config: init lại chỉ tạo phần còn thiếu, không đụng lịch sử.
            self._git(project, "init", "-q")
            if (folder / ".git" / "MERGE_HEAD").exists():
                self._git(project, "merge", "--abort")
            self._commit(project, "Sửa trực tiếp trong thư mục", "Chủ", "owner")
            self._git(project, "checkout", "-q", MAIN, "--")
            try:
                yield folder
            finally:
                if (folder / ".git" / "MERGE_HEAD").exists():
                    self._git(project, "merge", "--abort")
                self._git(project, "reset", "-q", "--hard")
                self._git(project, "clean", "-fdq")
                self._git(project, "checkout", "-q", MAIN, "--")

    # ---------- đọc ----------

    def has_commit(self, project: str, sha: str) -> bool:
        if not _SHA.fullmatch(sha):
            return False
        return self._run(project, "cat-file", "-e", f"{sha}^{{commit}}").returncode == 0

    def files(self, project: str, branch: str = MAIN) -> list[dict[str, Any]]:
        rows = []
        for line in self._git(project, "ls-tree", "-r", "-l", "-z", self._need(project, branch)).decode("utf-8", "replace").split("\0"):
            if line:
                info, _, path = line.partition("\t")
                size = info.split()[-1]
                rows.append({"path": path, "size": int(size) if size.isdigit() else 0})
        return rows

    def branches(self, project: str) -> list[dict[str, Any]]:
        fmt = "%(refname:strip=2)%09%(authorname)%09%(committerdate:unix)%09%(subject)"
        rows = []
        for line in self._text(project, "for-each-ref", "--sort=-committerdate", f"--format={fmt}", "refs/heads/").splitlines():
            name, author, at, subject = (line.split("\t", 3) + ["", "", ""])[:4]
            ahead = 0 if name == MAIN else int(self._text(project, "rev-list", "--count", f"refs/heads/{MAIN}..refs/heads/{name}"))
            rows.append({"name": name, "author": author, "t": int(at or 0) * 1000, "subject": subject, "ahead": ahead})
        return sorted(rows, key=lambda r: r["name"] != MAIN)

    def log(self, project: str, branch: str = MAIN, limit: int = 30) -> list[dict[str, Any]]:
        out = self._text(project, "log", f"-{limit}", "--format=%h%x09%an%x09%ct%x09%s", self._need(project, branch), "--")
        rows = [(line.split("\t", 3) + [""])[:4] for line in out.splitlines()]
        return [{"sha": a, "author": b, "t": int(c) * 1000, "subject": d} for a, b, c, d in rows]

    def raw(self, project: str, path: str, branch: str = MAIN) -> bytes:
        ref = self._need(project, branch)
        done = self._run(project, "cat-file", "blob", f"{ref}:{path}")
        if done.returncode:
            raise ProjectError(f"Không có file {path} trên nhánh {branch}.")
        return done.stdout

    def read(self, project: str, path: str, branch: str = MAIN) -> str:
        """Nội dung dạng chữ; .docx đổi sang markdown."""
        data = self.raw(project, path, branch)
        if path.lower().endswith(".docx"):
            with tempfile.TemporaryDirectory() as tmp:
                copy = Path(tmp) / "a.docx"
                copy.write_bytes(data)
                try:
                    return reader.read_text(copy)
                except DocError as exc:
                    raise ProjectError(str(exc)) from None
        if b"\0" in data[:4096]:
            raise ProjectError(f"{path} không phải file chữ.")
        return data.decode("utf-8", "replace")

    def diff(self, project: str, branch: str, limit: int = 60_000) -> str:
        """Nhánh này thêm gì so với main."""
        text = self._text(project, "diff", "--no-ext-diff", "--no-textconv", f"refs/heads/{MAIN}...{self._need(project, branch)}", "--")
        return text if len(text) <= limit else text[:limit] + f"\n… (còn {len(text) - limit} ký tự)"

    def archive(self, project: str, branch: str = MAIN) -> bytes:
        self.get(project)
        return self._git(project, "archive", "--format=zip", f"--prefix={project}/", self._need(project, branch))

    # ---------- ghi ----------

    @contextmanager
    def _on_branch(self, project: str, branch: str) -> Iterator[Path]:
        branch = check_branch(branch)
        with self._writing(project) as folder:
            if sum(p.stat().st_size for p in folder.rglob("*") if p.is_file()) > MAX_BYTES:
                raise ProjectError("Dự án đã quá lớn, không ghi thêm được.")
            if self.exists(project, branch):
                self._git(project, "checkout", "-q", branch, "--")
            else:
                self._git(project, "checkout", "-q", "-b", branch, MAIN)
            yield folder

    @staticmethod
    def _inside(folder: Path, path: str) -> Path:
        target = folder / path
        if folder.resolve() not in target.resolve().parents:
            raise ProjectError("Đường dẫn file không hợp lệ.")
        return target

    def _save(self, project: str, folder: Path, path: str, message: str, name: str, who: str) -> dict[str, Any]:
        self._git(project, "add", "-f", "-A", "--", path)
        changed = self._commit(project, " ".join(message.split())[:120] or f"Sửa {path}", name, who)
        sha = self._text(project, "rev-parse", "--short", "HEAD").strip()
        return {"ok": True, "file": path, "commit": sha} if changed else {"ok": True, "file": path, "ghi_chu": "Nội dung không đổi, không có commit mới."}

    def write(self, project: str, branch: str, path: str, text: str, message: str, name: str, who: str, *, append: bool = False) -> dict[str, Any]:
        path = check_path(path)
        with self._on_branch(project, branch) as folder:
            target = self._inside(folder, path)
            if not target.exists() and len(self.files(project, branch)) >= MAX_FILES:
                raise ProjectError(f"Dự án đã có {MAX_FILES} file, không thêm được nữa.")
            if append and target.is_file():
                text = (reader.read_text(target) if path.lower().endswith(".docx") else target.read_text(encoding="utf-8")) + text
            if len(text) > MAX_CHARS:
                raise ProjectError(f"File quá dài (tối đa {MAX_CHARS} ký tự).")
            try:
                target.parent.mkdir(parents=True, exist_ok=True)
                if path.lower().endswith(".docx"):
                    writer.markdown_to_docx(text, target)
                else:
                    target.write_text(text, encoding="utf-8", newline="\n")
            except OSError as exc:
                raise ProjectError(f"Không ghi được {path}: {exc.strerror}") from None
            return self._save(project, folder, path, message, name, who)

    def replace(self, project: str, branch: str, path: str, old: str, new: str, message: str, name: str, who: str) -> dict[str, Any]:
        """Thay đúng một đoạn: đoạn cũ phải có đúng một chỗ trong file."""
        path = check_path(path)
        with self._on_branch(project, branch) as folder:
            target = self._inside(folder, path)
            if not target.is_file():
                raise ProjectError(f"Không có file {path} trên nhánh {branch}.")
            if path.lower().endswith(".docx"):
                try:
                    if not old or not editor.replace_text(target, old, new):
                        raise ProjectError("Không thấy đoạn cũ trong file.")
                except DocError as exc:
                    raise ProjectError(str(exc)) from None
            else:
                text = target.read_text(encoding="utf-8")
                count = text.count(old) if old else 0
                if count != 1:
                    raise ProjectError("Không thấy đoạn cũ trong file. Đọc lại file rồi chép đúng từng ký tự." if not count
                                       else f"Đoạn cũ có {count} chỗ giống nhau. Chép dài hơn để chỉ đúng một chỗ.")
                text = text.replace(old, new)
                if len(text) > MAX_CHARS:
                    raise ProjectError(f"File quá dài (tối đa {MAX_CHARS} ký tự).")
                target.write_text(text, encoding="utf-8", newline="\n")
            return self._save(project, folder, path, message, name, who)

    def delete(self, project: str, branch: str, path: str, message: str, name: str, who: str) -> dict[str, Any]:
        path = check_path(path)
        with self._on_branch(project, branch) as folder:
            target = self._inside(folder, path)
            if not target.is_file():
                raise ProjectError(f"Không có file {path} trên nhánh {branch}.")
            target.unlink()
            return self._save(project, folder, path, message or f"Xoá {path}", name, who)

    def merge(self, project: str, branch: str, name: str, who: str, *, reviewer: bool = False) -> dict[str, Any]:
        """Gộp nhánh việc vào main. `reviewer`: agent gộp phải là người khác, không tự duyệt việc của chính mình."""
        branch = check_branch(branch)
        ref = self._need(project, branch)
        with self._writing(project):
            authors = set(self._text(project, "log", "--format=%ae", f"{MAIN}..{ref}").split())
            if not authors:
                raise ProjectError(f"Nhánh {branch} không có gì mới so với main.")
            if reviewer and f"{who}@agents.pylos.invalid" in authors:
                raise ProjectError("Bạn có viết trong nhánh này nên không tự duyệt được. Gọi một agent khác xem lại rồi gộp.")
            done = self._run(project, "merge", "--no-ff", "-q", "-m", f"Gộp {branch}", ref, env=self._identity(name, who))
            if done.returncode:
                files = self._text(project, "diff", "--name-only", "--diff-filter=U").split("\n")
                raise ProjectError(f"Không gộp được, hai bên cùng sửa: {', '.join(f for f in files if f) or '(không rõ file)'}. "
                                   "Tạo nhánh mới từ main rồi làm lại phần đó.")
            self._git(project, "branch", "-q", "-D", branch)
            return {"ok": True, "da_gop": branch, "commit": self._text(project, "rev-parse", "--short", "HEAD").strip()}

    def restore(self, project: str, sha: str) -> dict[str, Any]:
        """Đưa main về nội dung của một bản cũ bằng một commit mới: không mất bản nào."""
        if not _SHA.fullmatch(sha or ""):
            raise ProjectError("Mã bản cũ không hợp lệ.")
        with self._writing(project):
            if self._run(project, "merge-base", "--is-ancestor", sha, MAIN).returncode:
                raise ProjectError("Bản này không nằm trong lịch sử của main.")
            self._git(project, "read-tree", "-u", "--reset", sha)
            if not self._commit(project, f"Quay về bản {sha}", "Chủ", "owner"):
                raise ProjectError("Main đang giống hệt bản này rồi.")
            return {"ok": True, "commit": self._text(project, "rev-parse", "--short", "HEAD").strip()}


__all__ = ["MAIN", "ProjectError", "Projects", "check_branch", "check_path"]
