"""Chốt chặn "diễn": agent khoe đã làm việc gì trong khi hệ thống không ghi nhận công cụ nào đã chạy.

Dò theo mẫu câu, không hỏi AI: rẻ và không cãi được. Chỉ bắt lời kể về chính người nói ("tôi đã tối ưu", "đã gửi rồi"),
không bắt "bạn đã gửi" hay "đã hiểu"."""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable

from pylos.lobby.office.agent_tools import current_names

_ACTIONS = ("tối ưu", "cấu hình", "lên lịch", "đặt lịch", "dời", "gửi", "nạp", "cập nhật", "tổng hợp", "kiểm tra", "rà soát", "chạy", "test",
            "triển khai", "cài", "sửa", "viết", "tạo", "thêm", "xoá", "xóa", "đẩy", "gộp", "ghi", "lưu", "đo", "theo dõi", "giám sát", "phân tích",
            "tra", "tìm", "thu thập", "xử lý", "hoàn thành", "hoàn tất", "làm xong", "chuẩn bị", "thiết lập", "tích hợp", "backup", "sao lưu", "deploy",
            "bắt đầu", "thực hiện", "đọc", "xem", "code", "fix", "setup", "điều chỉnh", "thay đổi", "chỉnh", "khởi động", "bật", "tắt", "đồng bộ", "nhận được")
_CLAIM = re.compile(r"(?:(?:^|[.!?:;,\n])\s*|\b(?:tôi|mình|em|tớ|chúng tôi|chúng ta|bọn mình)\s+)(?:cũng\s+|vừa\s+|mới\s+)*(?:đã|vừa|vừa mới|đang)\s+"
                    r"(?:" + "|".join(sorted(map(re.escape, _ACTIONS), key=len, reverse=True)) + r")\b", re.I)
# Lời hứa "tôi sẽ sửa...": agent chỉ làm được việc trong lượt đang nói, nên hứa mà không chạy công cụ là việc đứng luôn.
_PROMISE = re.compile(r"(?:\b(?:tôi|mình|em|tớ)\s+sẽ|\bđể\s+(?:tôi|mình|em|tớ))\s+(?:cũng\s+|bắt tay vào\s+)?(?:"
                      + "|".join(sorted(map(re.escape, _ACTIONS), key=len, reverse=True)) + r")\b", re.I)
# Nói đã chạy / đã test code thì chỉ công cụ chạy thử mới chứng minh được.
RUN_TOOL = "project_play_test"
_RAN = re.compile(r"\bđã\s+(?:chạy\s+(?:được|thử|ổn|tốt|mượt)|test|chơi thử|kiểm thử)\b", re.I)
# Công cụ chỉ ghi sổ riêng của agent: chạy xong không chứng minh được việc gì bên ngoài.
_PRIVATE = {"remember"}

NUDGE = ("[Hệ thống] Tin bạn vừa viết nói là đã, đang hoặc sẽ làm việc gì đó mà hệ thống không ghi nhận công cụ nào làm việc đó. Tin đó KHÔNG được đăng. "
         "Bạn chỉ làm được việc ngay trong lượt này, hết lượt là dừng. Chỉ nói đã chạy hay đã test khi công cụ project_play_test đã chạy. "
         "Viết lại: có công cụ làm được thì gọi ngay bây giờ rồi báo kết quả thật; không có thì nói thẳng là chưa làm và không làm được. "
         "Những việc bạn kể trước đây mà không có bằng chứng cũng là chưa làm, đừng nhắc lại như thật.")
ADMIT = "Mình chưa làm việc đó: hệ thống không ghi nhận mình chạy công cụ nào. Những gì mình kể trước đó mà không có bằng chứng thì coi như chưa có."


def proven(tools: Iterable[str]) -> bool:
    """Có ít nhất một công cụ thật đã chạy thành công."""
    return any(not t.endswith("(lỗi)") and t not in _PRIVATE for t in current_names(tools))


def claims_work(text: str) -> bool:
    return bool(_CLAIM.search(unicodedata.normalize("NFC", text)))


def promises_work(text: str) -> bool:
    return bool(_PROMISE.search(unicodedata.normalize("NFC", text)))


def claims_it_ran(text: str) -> bool:
    return bool(_RAN.search(unicodedata.normalize("NFC", text)))


def is_fake(text: str, tools: Iterable[str], shown: Iterable[str] = (), *, can_work: bool = False) -> bool:
    """`tools`: công cụ chạy trong lượt này. `shown`: trong các tin trước của agent. `can_work`: đang có dự án, hứa là phải làm ngay."""
    tools, shown = current_names(tools), current_names(shown)
    if claims_it_ran(text) and RUN_TOOL not in (*tools, *shown):
        return True
    if claims_work(text) and not proven([*tools, *shown]):
        return True
    return can_work and promises_work(text) and not proven(tools)


__all__ = ["ADMIT", "NUDGE", "RUN_TOOL", "claims_it_ran", "claims_work", "is_fake", "promises_work", "proven"]
