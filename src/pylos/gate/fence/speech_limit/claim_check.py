"""Chốt chặn "diễn": agent khoe đã làm việc gì trong khi hệ thống không ghi nhận công cụ nào đã chạy.

Dò theo mẫu câu, không hỏi AI: rẻ và không cãi được. Chỉ bắt lời kể về chính người nói ("tôi đã tối ưu", "đã gửi rồi"),
không bắt "bạn đã gửi" hay "đã hiểu"."""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable

_ACTIONS = ("tối ưu", "cấu hình", "lên lịch", "đặt lịch", "dời", "gửi", "nạp", "cập nhật", "tổng hợp", "kiểm tra", "rà soát", "chạy", "test",
            "triển khai", "cài", "sửa", "viết", "tạo", "thêm", "xoá", "xóa", "đẩy", "gộp", "ghi", "lưu", "đo", "theo dõi", "giám sát", "phân tích",
            "tra", "tìm", "thu thập", "xử lý", "hoàn thành", "hoàn tất", "làm xong", "chuẩn bị", "thiết lập", "tích hợp", "backup", "sao lưu", "deploy",
            "code", "fix", "setup", "điều chỉnh", "thay đổi", "chỉnh", "khởi động", "bật", "tắt", "đồng bộ", "nhận được")
_CLAIM = re.compile(r"(?:(?:^|[.!?:;,\n])\s*|\b(?:tôi|mình|em|tớ|chúng tôi|chúng ta|bọn mình)\s+)(?:cũng\s+|vừa\s+|mới\s+)*(?:đã|vừa|vừa mới|đang)\s+"
                    r"(?:" + "|".join(sorted(map(re.escape, _ACTIONS), key=len, reverse=True)) + r")\b", re.I)
# Công cụ chỉ ghi sổ riêng của agent: chạy xong không chứng minh được việc gì bên ngoài.
_PRIVATE = {"ghi_nho"}

NUDGE = ("[Hệ thống] Tin bạn vừa viết nói là đã hoặc đang làm việc gì đó, nhưng hệ thống ghi nhận bạn không chạy công cụ nào. Tin đó KHÔNG được đăng. "
         "Viết lại: có công cụ làm được thì gọi ngay bây giờ rồi báo kết quả thật; không có thì nói thẳng là chưa làm và không làm được. "
         "Những việc bạn kể trước đây mà không có bằng chứng cũng là chưa làm, đừng nhắc lại như thật.")
ADMIT = "Mình chưa làm việc đó: hệ thống không ghi nhận mình chạy công cụ nào. Những gì mình kể trước đó mà không có bằng chứng thì coi như chưa có."


def proven(tools: Iterable[str]) -> bool:
    """Có ít nhất một công cụ thật đã chạy thành công."""
    return any(not t.endswith("(lỗi)") and t not in _PRIVATE for t in tools)


def claims_work(text: str) -> bool:
    return bool(_CLAIM.search(unicodedata.normalize("NFC", text)))


__all__ = ["ADMIT", "NUDGE", "claims_work", "proven"]
