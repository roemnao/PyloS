"""Trí nhớ dài hạn của từng túp lều: huts/<chat_id>/long_term_memory/<tên>.md (các "file trí nhớ").

Mỗi file mở đầu bằng phần mô tả (name, description) để bộ lọc chọn file cần đọc. Code chỉ NỐI THÊM vào cuối file,
không bao giờ sửa hay xoá mục cũ: muốn đính chính thì ghi một mục mới, mục mới hơn được ưu tiên.

File đầu tiên là glossary.md: các từ riêng của nhóm, mỗi từ một mục "## <từ>" kèm các cách viết khác."""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Callable

from pylos.lobby.dispatch.clock.vietnam_time import now_vn
from pylos.lobby.dispatch.shared.data_stores import safe_name

log = logging.getLogger(__name__)

MEMORY_DIR = "long_term_memory"
GLOSSARY = "glossary"
GLOSSARY_HEADER = (
    "---\n"
    "name: glossary\n"
    "description: Từ và tên riêng nhóm này dùng (đơn vị, ban, project, biệt danh), kèm các cách viết khác. Đọc khi tin "
    "nhắc tới một từ lạ, viết tắt, hoặc thứ trợ lý chưa thấy trong lịch sử.\n"
    "---\n"
    "# Từ riêng của nhóm\n"
)
ENTRY_MARK = "## "
ALIASES_LABEL = "- Cách viết khác: "
MAX_TERM_CHARS = 80
MAX_ALIASES = 10
MAX_MEANING_CHARS = 500
MAX_PER_DAY = 20  # số mục ghi mỗi ngày cho một túp lều (chặn spam)

_ENTRY = re.compile(rf"(?m)^(?={ENTRY_MARK})")


class MemoryError_(ValueError):
    """Không ghi được mục mới; thông báo đã sẵn sàng để đưa cho model."""


@dataclass(frozen=True)
class MemoryFile:
    name: str
    description: str
    body: str


def _parse(text: str) -> tuple[dict[str, str], str]:
    """(phần mô tả, thân). Không có phần mô tả đúng dạng thì trả ({}, text)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            meta = {}
            for line in lines[1:end]:
                key, sep, value = line.partition(":")
                if sep:
                    meta[key.strip().lower()] = value.strip()
            return meta, "\n".join(lines[end + 1:]).strip()
    return {}, text


def _norm(text: str) -> str:
    """Không phân biệt hoa thường; GIỮ dấu tiếng Việt ("ban" khác "bạn")."""
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def _one_line(text: object, limit: int) -> str:
    cleaned = str(text or "").replace("<!--", "").replace("-->", "").replace("---", "-")
    return " ".join(cleaned.split()).strip("# ")[:limit].strip()


def _terms(entry: str) -> list[str]:
    """Từ chính và các cách viết khác của một mục."""
    lines = entry.splitlines()
    names = [lines[0][len(ENTRY_MARK):].strip()]
    for line in lines[1:]:
        if line.startswith(ALIASES_LABEL):
            names += [a.strip() for a in line[len(ALIASES_LABEL):].split(",")]
    return [n for n in names if n]


def _entries(body: str) -> tuple[str, list[str]]:
    head, *entries = _ENTRY.split(body)
    if body.startswith(ENTRY_MARK):
        head, entries = "", [body if not entries else head, *entries]
    return head.strip(), [e.strip() for e in entries if e.strip()]


def _clip(body: str, limit: int) -> str:
    """Giữ tiêu đề và các mục MỚI nhất vừa trong `limit` ký tự (bản trên đĩa không đổi)."""
    if limit <= 0 or len(body) <= limit:
        return body
    head, entries = _entries(body)
    kept: list[str] = []
    used = len(head)
    for entry in reversed(entries):
        if used + len(entry) + 2 > limit:
            break
        kept.append(entry)
        used += len(entry) + 2
    return "\n\n".join(part for part in (head, *reversed(kept)) if part)


class LongTermMemory:
    def __init__(self, huts_dir: Path, today: Callable[[], date] | None = None) -> None:
        self._dir = huts_dir
        self._today = today or (lambda: now_vn().date())
        self._cache: dict[Path, tuple[tuple[int, int], MemoryFile | None]] = {}

    def folder(self, chat_id: str) -> Path:
        return self._dir / safe_name(chat_id) / MEMORY_DIR

    def path(self, chat_id: str, name: str) -> Path:
        return self.folder(chat_id) / f"{safe_name(name)}.md"

    def _load(self, path: Path) -> MemoryFile | None:
        try:
            stat = path.stat()
            stamp = (stat.st_mtime_ns, stat.st_size)
            cached = self._cache.get(path)
            if cached is None or cached[0] != stamp:
                meta, body = _parse(path.read_text(encoding="utf-8"))
                found = None
                if meta.get("description"):
                    found = MemoryFile(path.stem, meta["description"], body)
                else:
                    log.warning("File trí nhớ %s thiếu phần mô tả (--- name, description ---), bỏ qua", path)
                cached = self._cache[path] = (stamp, found)
        except (OSError, UnicodeDecodeError) as exc:
            log.warning("Không đọc được file trí nhớ %s: %s", path, exc)
            return None
        return cached[1]

    def files(self, chat_id: str) -> list[MemoryFile]:
        folder = self.folder(chat_id)
        if not folder.is_dir():
            return []
        return [f for f in map(self._load, sorted(folder.glob("*.md"))) if f is not None]

    def catalog(self, chat_id: str) -> list[tuple[str, str]]:
        return [(f.name, f.description) for f in self.files(chat_id)]

    def read(self, chat_id: str, names: tuple[str, ...] | list[str], limit: int = 0) -> list[tuple[str, str]]:
        """[(tên, thân file đã cắt theo `limit`)] của những file được chọn và có thật."""
        return [(f.name, _clip(f.body, limit)) for f in self.files(chat_id) if f.name in names and f.body]

    def find_terms(self, chat_id: str, text: str) -> list[str]:
        """Các từ đã ghi có trong `text` (khớp trọn từ, không cần AI)."""
        haystack = _norm(text)
        if not haystack:
            return []
        found: list[str] = []
        for file in self.files(chat_id):
            for entry in _entries(file.body)[1]:
                names = _terms(entry)
                if any(len(n) > 1 and re.search(rf"(?<!\w){re.escape(_norm(n))}(?!\w)", haystack) for n in names):
                    if names[0] not in found:
                        found.append(names[0])
        return found

    def ensure_defaults(self, chat_id: str) -> Path:
        """Tạo glossary.md nếu chưa có (chạy lại bao nhiêu lần cũng được)."""
        path = self.path(chat_id, GLOSSARY)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("x", encoding="utf-8") as f:
                f.write(GLOSSARY_HEADER)
        except FileExistsError:
            pass
        return path

    def append_term(self, chat_id: str, term: str, aliases: list[str], meaning: str, by: str) -> bool:
        """Nối một mục vào glossary.md. False: đã có đúng nghĩa này nên không ghi thêm."""
        term = _one_line(term, MAX_TERM_CHARS)
        meaning = _one_line(meaning, MAX_MEANING_CHARS)
        if not term or not meaning:
            raise MemoryError_("Cần cả từ và nghĩa.")
        others: list[str] = []
        for alias in aliases:
            alias = _one_line(alias, MAX_TERM_CHARS).replace(",", " ")
            if alias and _norm(alias) != _norm(term) and alias not in others:
                others.append(alias)
        others = others[:MAX_ALIASES]

        path = self.ensure_defaults(chat_id)
        old = path.read_text(encoding="utf-8")
        day = f"{self._today():%d/%m/%Y}"
        wanted = {_norm(n) for n in (term, *others)}
        same = [e for e in _entries(_parse(old)[1])[1] if wanted & {_norm(n) for n in _terms(e)}]
        if same:
            latest = same[-1]
            known = {_norm(n) for e in same for n in _terms(e)}
            if f"- Nghĩa: {meaning}" in latest.splitlines() and wanted <= known:
                return False
        if sum(1 for line in old.splitlines() if line.startswith("- Ghi bởi: ") and line.endswith(f", {day}")) >= MAX_PER_DAY:
            raise MemoryError_(f"Hôm nay đã ghi {MAX_PER_DAY} mục, mai ghi tiếp.")

        lines = [f"{ENTRY_MARK}{term}"]
        if others:
            lines.append(ALIASES_LABEL + ", ".join(others))
        lines.append(f"- Nghĩa: {meaning}")
        if same:
            lines.append("- Đính chính: mục này thay cho mục cũ cùng từ")
        lines.append(f"- Ghi bởi: {_one_line(by, MAX_TERM_CHARS) or '?'}, {day}")
        with path.open("a", encoding="utf-8") as f:
            f.write(("" if old.endswith("\n") else "\n") + "\n" + "\n".join(lines) + "\n")
        return True
