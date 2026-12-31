import pytest

from pylos.gate.fence.speech_limit.claim_check import ADMIT, claims_work, proven


@pytest.mark.parametrize("text", [
    "@Chủ, tôi đã tối ưu xong các phần lõi: script backup đã dời sang khung giờ thấp điểm.",
    "Mọi thứ đã sẵn sàng, tôi đã lên lịch ping job giữ ấm.",
    "@Pylos, tôi đã tổng hợp dữ liệu các cụm từ chúc mừng.", "Đã nhận được, tôi sẽ nạp ngay.", "Mình đang theo dõi sát tải."])
def test_real_fakes_are_caught(text):
    assert claims_work(text)


@pytest.mark.parametrize("text", [
    "Đã hiểu, tôi sẽ không đào sâu nữa.", "Bạn đã gửi tệp đó chưa?", "Mình chưa làm gì cả, mình không có công cụ để đo tải.",
    "Theo mình nên viết lại phần này.", ADMIT])
def test_ordinary_talk_passes(text):
    assert not claims_work(text)


def test_only_a_working_tool_is_proof():
    assert proven(["tim_web"]) and not proven([]) and not proven(["ghi_nho", "tim_web (lỗi)"])
