from types import SimpleNamespace

import pytest

from pylos.residential.residents.pylos import gemini_agent
from pylos.residential.residents.pylos.gemini_agent import GeminiAgent, _quota_wait
from pylos.lobby.office.agent_tools import ToolRegistry


class Quota(Exception):
    code = 429


def test_only_per_minute_quota_is_worth_waiting_for():
    assert _quota_wait(Quota("Please retry in 52.8s.")) == pytest.approx(53.8)
    assert _quota_wait(Quota("'retryDelay': '12s'")) == 13
    assert not _quota_wait(Quota("GenerateRequestsPerDay... retry in 5s")) and not _quota_wait(Quota("retry in 3000s"))


async def test_reply_waits_then_asks_again(monkeypatch):
    slept, calls = [], []

    async def sleep(seconds):
        slept.append(seconds)

    async def generate(**kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise Quota("Please retry in 7s.")
        return SimpleNamespace(text="xong", function_calls=[], usage_metadata=None, candidates=[])

    monkeypatch.setattr(gemini_agent.asyncio, "sleep", sleep)
    client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    agent = GeminiAgent("k", "m", ToolRegistry(), client=client)
    reply = await agent.reply("s", [gemini_agent.Turn("user", "chào")], None)
    assert reply.text == "xong" and slept == [8.0]
