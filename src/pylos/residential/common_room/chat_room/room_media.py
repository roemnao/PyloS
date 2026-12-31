"""Ảnh của nhóm agent: ảnh chủ gửi vào nhóm, avatar và màu của từng người. Nằm trong túp lều của nhóm.

  huts/agents-room/images/<tên>.jpg|png|webp   ảnh trong tin nhắn (nhật ký chỉ ghi tên file)
  huts/agents-room/looks.txt                   {"<id>": {"color": "#rrggbb", "avatar": "data:image/..."}}
"""

from __future__ import annotations

import base64
import binascii
import re
import secrets
from pathlib import Path
from typing import Any

from pylos.lobby.dispatch.shared.text_files import JsonObjectFile
from pylos.residential.common_room.chat_room.room_store import ROOM_ID

MAX_IMAGE = 2 * 1024 * 1024
MAX_AVATAR = 80_000  # ký tự data URL; trang quản lý đã thu nhỏ còn 128px
TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
_DATA_URL = re.compile(r"data:(image/(?:jpeg|png|webp));base64,([A-Za-z0-9+/=]+)")
_NAME = re.compile(r"[0-9a-f]{16}\.(jpg|png|webp)")
_COLOR = re.compile(r"#[0-9a-fA-F]{6}")


def decode(data_url: str) -> tuple[bytes, str]:
    """(dữ liệu, đuôi file). ValueError nếu không phải ảnh JPG / PNG / WebP hoặc quá lớn."""
    found = _DATA_URL.fullmatch(data_url or "")
    if not found:
        raise ValueError("Chỉ nhận ảnh JPG, PNG hoặc WebP")
    try:
        data = base64.b64decode(found.group(2), validate=True)
    except binascii.Error:
        raise ValueError("Ảnh bị hỏng") from None
    mime = found.group(1)
    real = {"image/jpeg": data[:3] == b"\xff\xd8\xff", "image/png": data[:8] == b"\x89PNG\r\n\x1a\n",
            "image/webp": data[:4] == b"RIFF" and data[8:12] == b"WEBP"}[mime]
    if not real:
        raise ValueError("Nội dung không đúng là ảnh")
    if len(data) > MAX_IMAGE:
        raise ValueError("Ảnh quá lớn (tối đa 2 MB)")
    return data, TYPES[mime]


def save_image(huts_dir: Path, data_url: str) -> str:
    data, suffix = decode(data_url)
    name = secrets.token_hex(8) + suffix
    folder = huts_dir / ROOM_ID / "images"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)
    return name


def image_path(huts_dir: Path, name: str) -> Path | None:
    path = huts_dir / ROOM_ID / "images" / str(name)
    return path if _NAME.fullmatch(str(name)) and path.is_file() else None


def mime_of(path: Path) -> str:
    return next(mime for mime, suffix in TYPES.items() if suffix == path.suffix)


def looks(huts_dir: Path) -> dict[str, dict[str, str]]:
    data = JsonObjectFile(huts_dir / ROOM_ID / "looks.txt").read()
    return {k: v for k, v in data.items() if isinstance(v, dict)}


def set_look(huts_dir: Path, who: str, *, color: Any = None, avatar: Any = None) -> dict[str, str]:
    """`avatar` rỗng: bỏ ảnh, dùng lại chữ cái đầu."""
    every = looks(huts_dir)
    mine = dict(every.get(who) or {})
    if color is not None:
        if not isinstance(color, str) or not _COLOR.fullmatch(color):
            raise ValueError("Màu phải có dạng #rrggbb")
        mine["color"] = color.lower()
    if avatar is not None:
        if avatar == "":
            mine.pop("avatar", None)
        else:
            if not isinstance(avatar, str) or len(avatar) > MAX_AVATAR:
                raise ValueError("Ảnh đại diện quá lớn")
            decode(avatar)
            mine["avatar"] = avatar
    (huts_dir / ROOM_ID).mkdir(parents=True, exist_ok=True)
    JsonObjectFile(huts_dir / ROOM_ID / "looks.txt").write({**every, who: mine})
    return mine


__all__ = ["MAX_IMAGE", "decode", "image_path", "looks", "mime_of", "save_image", "set_look"]
