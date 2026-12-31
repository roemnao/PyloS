import pytest

from pylos.gate.fence.speech_limit.claim_check import ADMIT, claims_work, is_fake, proven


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
    assert proven(["web_search"]) and not proven([]) and not proven(["remember", "web_search (lỗi)"])


def test_promises_count_only_when_the_agent_could_do_the_work():
    text = "Tôi sẽ triển khai thêm mảng objects trên nhánh. Đã bắt đầu thực hiện."
    assert is_fake(text, []) and is_fake("Để tôi đọc file index.html", [], can_work=True)
    assert not is_fake("Để tôi đọc file index.html", [])
    assert not is_fake("Tôi sẽ sửa tiếp, vừa đọc xong.", ["project_read"], can_work=True)
    assert not is_fake("Tôi sẽ không đào sâu nữa.", [], can_work=True)


def test_nobody_can_run_code():
    assert is_fake("Khung code đã chạy được, nhưng thiếu va chạm.", ["project_read"])
    assert not is_fake("Code chưa chạy thử, bạn thử giúp. Đã chạy được chưa thì mình không biết.".split(".")[0], [])


def test_saying_it_ran_needs_the_run_tool():
    assert not is_fake("Mình đã chạy thử, không có lỗi.", ["project_play_test"])
    assert is_fake("Mình đã chạy thử, không có lỗi.", ["project_read", "project_play_test (lỗi)"])


def test_old_vietnamese_tool_names_in_stored_data_still_count():
    assert proven(["du_an_ghi"]) and not proven(["ghi_nho", "tim_web (lỗi)"])
    assert not is_fake("Mình đã chạy thử, không lỗi.", ["du_an_chay_thu"])
