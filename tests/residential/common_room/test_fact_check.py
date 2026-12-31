from types import SimpleNamespace

from conftest import make_settings
from pylos.lobby.dispatch.registry.agent_registry import DEFAULT_AGENTS, AgentRegistry
from pylos.lobby.office.agent_tools import Tool, ToolContext, ToolRegistry
from pylos.lobby.office.growth.apartment_store import Apartment
from pylos.lobby.office.projects.repo import Projects
from pylos.residential.common_room.chat_room import fact_check
from pylos.residential.common_room.chat_room.room_store import RoomStore

MIRA = DEFAULT_AGENTS[1]
CTX = ToolContext("agents-room", "mira", "Mira", False)
FAKE = "Tôi đã cấu hình ping job giữ ấm server vào khung giờ 2h sáng"


async def test_a_fake_is_removed_corrected_and_forgotten(tmp_path):
    settings = make_settings(tmp_path)
    store = RoomStore(settings.huts_dir)
    fake = store.append("khoa", "Khoa", FAKE, tools=[])
    home = Apartment(AgentRegistry(settings).apartment("mira"))
    home.note("Khoa đã cấu hình ping job giữ ấm server")
    home.note("Chủ thích game bắt đồ vật rơi")
    kit = ToolRegistry(fact_check.tools(settings, MIRA, set()))
    listed = (await kit.call("check_messages", {}, CTX))["cac_tin"]
    assert listed[0]["dau_hieu_gia"]
    done = await kit.call("remove_fake_message", {"id": fake["id"], "reason": "không có công cụ nào làm việc này"}, CTX)
    assert done["ok"] and done["ghi_nho_da_quen"] == 1 and [r["text"] for r in home.notes.read_all()] == ["Chủ thích game bắt đồ vật rơi"]
    visible = store.messages(10)
    assert [m["id"] for m in visible] != [fake["id"]] and visible[0]["text"].startswith("Đính chính")
    assert visible[0]["tools"] == ["remove_fake_message"]
    assert store.messages(10, retracted=True)[0]["retracted"]["by"] == "Mira"
    assert "error" in await kit.call("remove_fake_message", {"id": fake["id"], "reason": "x"}, CTX)


async def test_an_opinion_needs_a_lookup_in_the_same_turn_before_it_can_be_removed(tmp_path):
    settings = make_settings(tmp_path)
    store = RoomStore(settings.huts_dir)
    news = store.append("khoa", "Khoa", "Năm nay giá vàng đứng yên", tools=[])
    owner = store.append("owner", "Chủ", "ừ")
    looked: set[str] = set()
    web = ToolRegistry([Tool("web_search", "", lambda a, c: {"answer": "vàng tăng"}), *fact_check.tools(settings, MIRA, looked)]).watch(("web_search",), looked)
    args = {"id": news["id"], "reason": "sai số liệu", "source": "https://example.com"}
    assert "error" in await web.call("remove_fake_message", args, CTX)
    await web.call("web_search", {}, CTX)
    assert "error" in await web.call("remove_fake_message", {**args, "id": owner["id"]}, CTX)
    assert (await web.call("remove_fake_message", args, CTX))["ok"]


def test_a_commit_that_does_not_exist_is_a_sign(tmp_path):
    settings = make_settings(tmp_path)
    store = Projects(settings)
    store.create("Game", "")
    store.update("game", active=True)
    real = store.log("game")[0]["sha"]
    assert not fact_check.signs(settings, {"text": f"xem commit {real}", "tools": []})
    assert "abcdef1" in fact_check.signs(settings, {"text": "xem commit abcdef1", "tools": []})[0]


def test_recalling_work_that_really_ran_is_not_a_fake(tmp_path):
    settings = make_settings(tmp_path)
    done = {"from": "khoa", "t": 1, "text": "xong", "tools": ["project_write"]}
    recap = {"from": "khoa", "t": 2, "text": "Tôi đã viết index.html", "tools": []}
    assert not fact_check.signs(settings, recap, [done, recap]) and fact_check.signs(settings, recap, [recap])
