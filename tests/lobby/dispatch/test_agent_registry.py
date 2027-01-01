from __future__ import annotations

import pytest

from pylos.lobby.dispatch.registry.agent_registry import MAIN_ID, AgentRegistry, RegistryError, slug
from pylos.lobby.dispatch.shared.config import PROJECT_ROOT
from pylos.lobby.dispatch.shared.userdata_paths import RESIDENTS_REL
from pylos.residential.common_room.chat_room import room_settings

from conftest import make_settings


@pytest.fixture
def registry(tmp_path):
    return AgentRegistry(make_settings(tmp_path))


def test_defaults_have_an_apartment_with_a_persona_in_git(registry):
    assert [a.id for a in registry.all()] == ["pylos", "mira", "khoa"]
    for agent in registry.all():
        assert (PROJECT_ROOT / RESIDENTS_REL / agent.id / "workspace" / "SOUL.md").is_file()


def test_create_update_remove(registry):
    made = registry.create(name="Bé Na", role="viết lách", aliases=["Na"], tools=["web_search", "assign_event"])
    assert (made.id, made.tools) == ("be_na", ("web_search",))  # tool đụng dữ liệu người dùng bị bỏ
    assert "viết lách" in registry.soul("be_na") and [a.id for a in registry.all()][-1] == "be_na"
    registry.update("be_na", {"enabled": False, "thinking": "sai", "id": "pylos"})
    assert registry.get("be_na").enabled is False and registry.get("be_na").thinking == ""
    registry.remove("be_na")
    assert registry.get("be_na") is None and registry.soul("be_na")  # căn hộ còn trên đĩa
    assert registry.create(name="Bé Na").id == "be_na_2"  # không đè lên căn hộ cũ


@pytest.mark.parametrize("fields", [{"name": "mira"}, {"name": "X", "aliases": ["KHOA"]}, {"name": "Lila"}, {"name": "Chủ"},
                                    {"name": "a:b"}, {"name": "  "}, {"name": "all"}, {"name": "=)"}])
def test_confusing_names_are_refused(registry, fields):
    with pytest.raises(RegistryError):
        registry.create(**fields)


def test_main_agent_stays(registry):
    with pytest.raises(RegistryError):
        registry.remove(MAIN_ID)
    registry._file.write({"agents": [{"id": "mira", "name": "Mira"}, {"id": "../x", "name": "Hỏng"}, {"id": "filter", "name": "F"}, 5]})
    assert [a.id for a in registry.all()] == ["pylos", "mira"]


def test_slug():
    assert [slug(n) for n in ("Đức Anh", "7 Up", "Ơ", "🙂")] == ["duc_anh", "agent_7_up", "o", "agent"]


def test_room_settings_are_clamped(tmp_path):
    settings = make_settings(tmp_path)
    saved = room_settings.save(settings, {"social_min_s": 300, "social_max_s": 10, "hourly_limit": -5, "daily_tokens": "x", "la": 1})
    assert (saved.social_min_s, saved.social_max_s, saved.hourly_limit, saved.daily_tokens) == (300, 300, 1, 60_000)
    assert room_settings.load(settings) == saved
