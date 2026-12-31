"""Gói dữ liệu để chuyển bot giữa máy local và VPS (xem docs/PLAN.md, mục Điều khiển VPS từ xa).

Gói là một file zip gồm:
  data/...                   toàn bộ Settings.data_dir (cài đặt nhóm, thống kê...)
  huts/...                   toàn bộ Settings.huts_dir (túp lều: memorydata, session của từng người / nhóm)
  projects/...               dự án các agent làm chung, kèm lịch sử git (không kèm .git/config và hook)
  workspace/...              Settings.workspace_dir, chỉ khi nó nằm ngoài data_dir
  agents/<id>/...            căn hộ (SOUL.md...) của các agent khác đang có trong sổ agent
  life/<id>/...              trí nhớ, tính cách tự phát triển và lịch riêng của từng agent (cả agent chính)
  filter_workspace/experience.md   lỗi cũ của bot lọc (/evaluate filter); tài liệu khác của bot lọc đi theo git
  system/processed_message_ids.txt   id tin đã xử lý, để bên nhận không trả lời lại tin cũ
  session/zalo_login_session.json    phiên acc Zalo cá nhân (nếu có)
  manifest.json              nơi gửi, giờ gửi, commit, chế độ nhận tin

Không bao giờ có settings.env, agent_keys.txt (khoá của mỗi máy khác nhau), log, file khoá/pid, hồ sơ cửa sổ.
Nhập gói thay thế dữ liệu hiện tại (sao lưu trước), nên chỉ làm khi bot ở máy nhận đang tắt.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import time
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

from pylos.lobby.dispatch.registry.agent_registry import MAIN_ID, RESERVED_IDS, AgentRegistry
from pylos.lobby.dispatch.shared.config import Settings
from pylos.lobby.dispatch.clock.vietnam_time import now_ms, now_vn
from pylos.gate.side_gate.vps import bot_process
from pylos.lobby.office.self_review.experience import EXPERIENCE_NAME
from pylos.lobby.office.model_calls.call_trace import is_trace_path
from pylos.lobby.dispatch.shared.userdata_paths import APARTMENT_DATA_DIRS, CONSOLE_TEST_DIR, HANDOVER_BACKUP_DIR, PROCESSED_IDS_FILE

MAX_FILES = 100_000
MAX_FILE_BYTES = 200 * 1024 * 1024
MAX_TOTAL_BYTES = 1024 * 1024 * 1024
KEEP_BACKUPS = 3

SKIP_DIRS = {".backup", CONSOLE_TEST_DIR, "__pycache__"}
SKIP_SUFFIXES = (".lock", ".pid", ".tmp")
MANIFEST = "manifest.json"
# Phiên bản bố cục dữ liệu trong gói. Tăng khi đổi chỗ lưu dữ liệu (vd túp lều); gói không ghi = bố cục 1.
LAYOUT_VERSION = 1
SESSION_ARC = "session/zalo_login_session.json"
IDS_ARC = f"system/{PROCESSED_IDS_FILE}"
FILTER_EXPERIENCE_ARC = f"filter_workspace/{EXPERIENCE_NAME}"


class HandoverError(Exception):
    """Thông báo đã sẵn sàng để hiện cho người dùng."""


def _skip(path: Path, root: Path) -> bool:
    rel = path.relative_to(root)
    return (any(part in SKIP_DIRS for part in rel.parts[:-1]) or path.name.endswith(SKIP_SUFFIXES)
            or is_trace_path(path))  # trace Gemini chỉ để gỡ lỗi, không mang theo máy mới


def _tree(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    return sorted(p for p in root.rglob("*") if p.is_file() and not _skip(p, root))


def _workspace_outside_data(settings: Settings) -> bool:
    try:
        settings.workspace_dir.resolve().relative_to(settings.data_dir.resolve())
    except ValueError:
        return True
    return False


# Phần của .git được mang theo. Cấu hình và hook thì không bao giờ: chúng có thể làm git chạy lệnh ở máy nhận.
_GIT_PARTS = {"HEAD", "packed-refs", "index", "objects", "refs", "logs"}


def _project_part(parts: tuple[str, ...]) -> bool:
    """`parts`: đường dẫn tính từ projects/, ví dụ ("game", ".git", "HEAD")."""
    lower = [p.lower() for p in parts]
    if ".git" not in lower:
        return True
    return len(parts) >= 3 and parts[1] == ".git" and lower.count(".git") == 1 and parts[2] in _GIT_PARTS and not parts[-1].endswith(".lock")


def _project_files(settings: Settings) -> list[Path]:
    root = settings.projects_dir
    return sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink() and _project_part(p.relative_to(root).parts)) if root.is_dir() else []


def _life_files(settings: Settings, agent_id: str) -> list[Path]:
    return [p for name in APARTMENT_DATA_DIRS for p in _tree(settings.residents_dir / agent_id / name)]


def _sources(settings: Settings, also: Iterable[str] = ()) -> list[tuple[str, Path]]:
    """[(tên trong zip, file thật)]"""
    items = [(f"data/{p.relative_to(settings.data_dir).as_posix()}", p) for p in _tree(settings.data_dir)]
    items += [(f"huts/{p.relative_to(settings.huts_dir).as_posix()}", p) for p in _tree(settings.huts_dir)]
    items += [(f"projects/{p.relative_to(settings.projects_dir).as_posix()}", p) for p in _project_files(settings)]
    if _workspace_outside_data(settings):
        items += [(f"workspace/{p.relative_to(settings.workspace_dir).as_posix()}", p) for p in _tree(settings.workspace_dir)]
    registry = AgentRegistry(settings)
    for agent in registry.all():
        if not agent.main:
            root = registry.workspace(agent.id)
            items += [(f"agents/{agent.id}/{p.relative_to(root).as_posix()}", p) for p in _tree(root)]
    for agent_id in dict.fromkeys([*(a.id for a in registry.all()), *also]):
        items += [(f"life/{agent_id}/{p.relative_to(registry.apartment(agent_id)).as_posix()}", p) for p in _life_files(settings, agent_id)]
    experience = settings.filter_workspace_dir / EXPERIENCE_NAME
    if experience.is_file():
        items.append((FILTER_EXPERIENCE_ARC, experience))
    ids = settings.system_dir / PROCESSED_IDS_FILE
    if ids.is_file():
        items.append((IDS_ARC, ids))
    if settings.zalo_session_file.is_file():
        items.append((SESSION_ARC, settings.zalo_session_file))
    return items


def export_bundle(settings: Settings, dest: Path, *, origin: str = "", also: Iterable[str] = ()) -> dict[str, Any]:
    """Ghi gói zip ra dest và trả về manifest. `also`: kèm đời sống của cả các agent này dù không còn trong sổ."""
    from bot import __version__

    sources = _sources(settings, also)
    manifest = {
        "origin": origin or socket.gethostname(), "created_at": now_ms(), "version": __version__,
        "layout": LAYOUT_VERSION, "projects": True,
        "receive_mode": settings.receive_mode, "files": len(sources),
        "bytes": sum(p.stat().st_size for _, p in sources),
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for arc, path in sources:
            zf.write(path, arc)
        zf.writestr(MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=2))
    return manifest


def _target(settings: Settings, arc: str) -> Path | None:
    """Đường dẫn thật cho một tên trong zip, hoặc None nếu tên không được phép."""
    if not arc or arc.startswith(("/", "\\")) or "\\" in arc or ":" in arc or "\x00" in arc:
        return None
    parts = PurePosixPath(arc).parts
    if any(p in ("", ".", "..") for p in parts):
        return None
    if arc == IDS_ARC:
        return settings.system_dir / PROCESSED_IDS_FILE
    if arc == SESSION_ARC:
        return settings.zalo_session_file
    if arc == FILTER_EXPERIENCE_ARC:
        return settings.filter_workspace_dir / EXPERIENCE_NAME
    if len(parts) >= 2 and parts[0] == "projects":
        target = settings.projects_dir.joinpath(*parts[1:])
        inside = settings.projects_dir.resolve() in target.resolve().parents
        return target if inside and _project_part(parts[1:]) else None
    if len(parts) >= 2 and parts[0] == "data":
        root = settings.data_dir
    elif len(parts) >= 2 and parts[0] == "huts":
        root = settings.huts_dir
    elif len(parts) >= 2 and parts[0] == "workspace" and _workspace_outside_data(settings):
        root = settings.workspace_dir
    elif (len(parts) >= 3 and parts[0] == "agents" and re.fullmatch(r"[a-z][a-z0-9_]{0,31}", parts[1])
          and parts[1] != MAIN_ID and parts[1] not in RESERVED_IDS):
        root, parts = settings.residents_dir / parts[1] / "workspace", parts[1:]
    elif (len(parts) >= 4 and parts[0] == "life" and re.fullmatch(r"[a-z][a-z0-9_]{0,31}", parts[1])
          and parts[1] not in RESERVED_IDS and parts[2] in APARTMENT_DATA_DIRS):
        root, parts = settings.residents_dir / parts[1] / parts[2], parts[2:]
    else:
        return None
    if any(p in SKIP_DIRS for p in parts[1:-1]) or parts[-1].endswith(SKIP_SUFFIXES):
        return None
    target = root.joinpath(*parts[1:])
    try:
        target.resolve().relative_to(root.resolve())
    except ValueError:
        return None
    return target


def read_manifest(zip_path: Path) -> dict[str, Any]:
    try:
        with zipfile.ZipFile(zip_path) as zf:
            return json.loads(zf.read(MANIFEST).decode("utf-8"))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile):
        raise HandoverError("Đây không phải gói chuyển bot hợp lệ.") from None


def validate_bundle(settings: Settings, zip_path: Path) -> list[tuple[zipfile.ZipInfo, Path]]:
    """Kiểm tra kỹ từng tên và kích thước trước khi ghi bất cứ thứ gì."""
    try:
        zf = zipfile.ZipFile(zip_path)
    except (OSError, zipfile.BadZipFile):
        raise HandoverError("Gói chuyển bot bị hỏng hoặc không phải file zip.") from None
    with zf:
        infos = [i for i in zf.infolist() if not i.is_dir()]
        if len(infos) > MAX_FILES:
            raise HandoverError("Gói có quá nhiều file.")
        plan: list[tuple[zipfile.ZipInfo, Path]] = []
        total = 0
        for info in infos:
            if info.filename == MANIFEST:
                continue
            target = _target(settings, info.filename)
            if target is None:
                raise HandoverError(f"Gói chứa đường dẫn không được phép: {info.filename!r}")
            if info.file_size > MAX_FILE_BYTES:
                raise HandoverError(f"File quá lớn trong gói: {info.filename}")
            total += info.file_size
            if total > MAX_TOTAL_BYTES:
                raise HandoverError("Gói quá lớn.")
            plan.append((info, target))
    return plan


def backup_dir(settings: Settings) -> Path:
    return settings.system_dir / HANDOVER_BACKUP_DIR


def _prune_backups(settings: Settings) -> None:
    for old in sorted(backup_dir(settings).glob("*.zip"))[:-KEEP_BACKUPS]:
        old.unlink(missing_ok=True)


def import_bundle(settings: Settings, zip_path: Path) -> dict[str, Any]:
    """Thay dữ liệu của máy này bằng gói. Từ chối khi bot đang chạy. Trả về manifest của gói."""
    if bot_process.is_running(settings, bot_process.BOT):
        raise HandoverError("Bot đang chạy ở máy nhận. Hãy tắt bot trước khi nhận dữ liệu.")
    manifest = read_manifest(zip_path)
    layout = manifest.get("layout", 1)
    if layout != LAYOUT_VERSION:
        raise HandoverError(f"Gói dùng bố cục dữ liệu {layout}, máy này dùng {LAYOUT_VERSION}. "
                            "Cập nhật code ở cả hai bên lên cùng bản rồi chuyển lại.")
    plan = validate_bundle(settings, zip_path)

    backup = backup_dir(settings) / f"{now_vn():%Y%m%d-%H%M%S}.zip"
    lives = sorted({info.filename.split("/")[1] for info, _ in plan if info.filename.startswith("life/")})
    export_bundle(settings, backup, origin="sao-luu-truoc-khi-nhan", also=lives)
    _prune_backups(settings)

    wanted = {target.resolve() for _, target in plan}
    with zipfile.ZipFile(zip_path) as zf:
        # Ghi file mới sang tên tạm trước; chỉ khi tất cả đã ghi xong mới đổi tên và xoá file thừa.
        staged: list[tuple[Path, Path]] = []
        try:
            for info, target in plan:
                target.parent.mkdir(parents=True, exist_ok=True)
                tmp = target.with_name(target.name + ".handover.tmp")
                with zf.open(info) as src, open(tmp, "wb") as out:
                    shutil.copyfileobj(src, out)
                staged.append((tmp, target))
        except Exception:
            for tmp, _ in staged:
                tmp.unlink(missing_ok=True)
            raise
    for tmp, target in staged:
        if target.exists():  # object của git là file chỉ đọc, Windows không cho ghi đè
            os.chmod(target, 0o644)
        for attempt in range(5):
            try:
                os.replace(tmp, target)
                break
            except PermissionError:
                if attempt == 4:
                    raise
                time.sleep(0.1 * (attempt + 1))
    # Bản sao phải giống hệt nơi gửi: bỏ file chỉ có ở máy này (đã có bản sao lưu).
    roots = [(settings.data_dir, "data"), (settings.huts_dir, "huts")]
    if _workspace_outside_data(settings):
        roots.append((settings.workspace_dir, "workspace"))
    for root, _ in roots:
        for path in _tree(root):
            if path.resolve() not in wanted:
                path.unlink(missing_ok=True)
    if manifest.get("projects"):  # gói của bản cũ không có phần này: giữ nguyên dự án ở đây
        for path in _project_files(settings):
            if path.resolve() not in wanted:
                os.chmod(path, 0o644)
                path.unlink(missing_ok=True)
    # Đời sống của agent: chỉ dọn agent có trong gói, gói của bản cũ không có phần này thì trí nhớ ở đây giữ nguyên.
    for agent_id in lives:
        for path in _life_files(settings, agent_id):
            if path.resolve() not in wanted:
                path.unlink(missing_ok=True)
    for path in (settings.system_dir / PROCESSED_IDS_FILE, settings.filter_workspace_dir / EXPERIENCE_NAME):
        if path.resolve() not in wanted:
            path.unlink(missing_ok=True)
    bot_process.clear_standby(settings)
    return manifest
