import re

from pylos.lobby.dispatch.registry.agent_registry import AgentRegistry
from pylos.lobby.office.agent_tools import OLD_NAMES, Tool, ToolContext, ToolRegistry, current_names, discover


async def test_an_old_name_still_reaches_the_renamed_tool():
    kit = ToolRegistry([Tool("web_search", "", lambda a, c: {"ok": True})])
    assert await kit.call("tim_web", {}, ToolContext("c", "u", "U", False)) == {"ok": True}
    assert kit.only(("tim_web",)).names() == ["web_search"]
    assert current_names(["lich_cua_toi", "du_an_ghi (lỗi)"]) == ["my_schedule", "my_events", "project_write (lỗi)"]


def test_every_shipped_tool_and_parameter_has_an_english_name():
    old = set(OLD_NAMES)
    for declared in discover().declarations():
        assert declared["name"] not in old and re.fullmatch(r"[a-z_]+", declared["name"])
        for name in declared["parameters_json_schema"].get("properties", {}):
            assert not re.search(r"(^|_)(ten|noi|dung|viec|lich|nguoi|nhom|tim|thay|ghi|ma)(_|$)", name), (declared["name"], name)


def test_saved_agents_keep_their_tools(tmp_path):
    from conftest import make_settings

    settings = make_settings(tmp_path)
    registry = AgentRegistry(settings)
    registry.update("mira", {"tools": ["web_search"]})
    path = next(p for p in tmp_path.rglob("*") if p.is_file() and "web_search" in p.read_text(encoding="utf-8", errors="ignore"))
    path.write_text(path.read_text(encoding="utf-8").replace("web_search", "tim_web"), encoding="utf-8")
    assert AgentRegistry(settings).get("mira").tools == ("web_search",)
