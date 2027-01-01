import os
from pathlib import Path

import pytest

from conftest import make_settings
from pylos.lobby.office.projects import play_test
from pylos.lobby.office.projects.repo import ProjectError, Projects

GAME = """<!doctype html><meta name=viewport content="width=device-width"><body style="margin:0"><p id=s>Điểm 0</p>
<script src="game.js"></script><img src="https://example.com/a.png"></body>"""
JS = "let n=0; addEventListener('pointerdown', () => { document.getElementById('s').textContent = 'Điểm ' + (++n); });"


def make(tmp_path, html=GAME, js=JS):
    store = Projects(make_settings(tmp_path))
    store.create("Game", "")
    store.write("game", "khoa/thu", "index.html", html, "trang", "Khoa", "khoa")
    store.write("game", "khoa/thu", "game.js", js, "mã", "Khoa", "khoa")
    return store


async def test_a_branch_without_a_page_is_refused(tmp_path):
    store = Projects(make_settings(tmp_path))
    store.create("Game", "")
    with pytest.raises(ProjectError):
        await play_test.play(store, "game", "main", [])


@pytest.fixture
def browser(monkeypatch):
    pytest.importorskip("playwright")
    if not os.environ.get("PYLOS_CHROMIUM") and Path("/opt/pw-browsers/chromium").exists():
        monkeypatch.setenv("PYLOS_CHROMIUM", "/opt/pw-browsers/chromium")
    if not os.environ.get("PYLOS_CHROMIUM"):
        pytest.skip("không có Chromium")


async def test_taps_change_the_screen_and_outside_requests_are_blocked(tmp_path, browser):
    report = await play_test.play(make(tmp_path), "game", "khoa/thu", [{"loai": "cham", "x": 50, "y": 50},
                                                                      {"loai": "vuot", "x": 20, "y": 80, "x2": 80, "y2": 80}])
    assert report["loi_js"] == [] or all("Content Security Policy" in e for e in report["loi_js"])
    assert report["thao_tac"][0]["man_hinh_doi"] and "Điểm" in report["chu_tren_man_hinh"] and not report["tu_chuyen_dong"]


async def test_js_errors_and_missing_files_are_reported(tmp_path, browser):
    store = make(tmp_path, html='<script src="thieu.js"></script><script src="game.js"></script>', js="khongCoHam();")
    report = await play_test.play(store, "game", "khoa/thu", [])
    assert any("khongCoHam" in e for e in report["loi_js"]) and any("thieu.js" in w for w in report["canh_bao"])


async def test_an_endless_loop_does_not_hang_the_bot(tmp_path, browser, monkeypatch):
    monkeypatch.setattr(play_test, "TOTAL_SECONDS", 4)
    report = await play_test.play(make(tmp_path, js="while (true) {}"), "game", "khoa/thu", [])
    assert any("treo" in e or "tiếp" in e for e in report["loi_js"])


async def test_a_browser_that_will_not_start_says_why(tmp_path, monkeypatch):
    pytest.importorskip("playwright")
    monkeypatch.setenv("PYLOS_CHROMIUM", str(tmp_path / "khong-co"))
    with pytest.raises(play_test.PlayTestUnavailable, match="khong-co"):
        await play_test.play(make(tmp_path), "game", "khoa/thu", [])
