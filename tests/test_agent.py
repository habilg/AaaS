"""These tests use a scripted model, so they need no API key and cost nothing."""

import copy
from types import SimpleNamespace

import pytest
from anthropic.types import Message

from hello_agent.agent import run_agent
from hello_agent.tools import run_tool


def reply(stop_reason, *content):
    return Message.model_validate(
        {
            "id": "msg_test",
            "type": "message",
            "role": "assistant",
            "model": "test",
            "content": list(content),
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 100, "output_tokens": 10},
        }
    )


def text(value):
    return {"type": "text", "text": value}


def tool_call(call_id, name, **arguments):
    return {"type": "tool_use", "id": call_id, "name": name, "input": arguments}


class ScriptedClient:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []
        self.messages = SimpleNamespace(create=self.create)

    def create(self, **request):
        self.requests.append(copy.deepcopy(request))
        return self.replies.pop(0)


def test_answers_without_tools():
    result = run_agent(ScriptedClient(reply("end_turn", text("Hello"))), "Hi")
    assert (result.answer, result.steps) == ("Hello", 1)


def test_sends_all_tool_results_back_to_the_model():
    client = ScriptedClient(
        reply(
            "tool_use",
            tool_call("a", "calculate", expression="6 * 7"),
            tool_call("b", "calculate", expression="1 / 0"),
        ),
        reply("end_turn", text("42")),
    )
    result = run_agent(client, "What is 6 * 7?")

    results = client.requests[1]["messages"][-1]["content"]
    assert [(r["tool_use_id"], r["is_error"]) for r in results] == [("a", False), ("b", True)]
    assert results[0]["content"] == "42"
    assert (result.answer, result.input_tokens, result.output_tokens) == ("42", 200, 20)
    assert result.cost == pytest.approx(0.00003)


def test_stops_at_the_step_limit():
    forever = [reply("tool_use", tool_call("a", "calculate", expression="1 + 1"))] * 10
    client = ScriptedClient(*forever)
    result = run_agent(client, "Loop", max_steps=3)
    assert result.stop_reason == "max_steps"
    assert len(client.requests) == 3


def test_does_not_run_tools_when_the_reply_was_cut_off():
    logs = []
    client = ScriptedClient(reply("max_tokens", tool_call("a", "calculate", expression="1")))
    result = run_agent(client, "Hi", log=logs.append)
    assert result.stop_reason == "max_tokens"
    assert logs == []


@pytest.mark.parametrize("expression", ["__import__('os').getcwd()", "9 ** 999999", "2 +"])
def test_calculator_rejects_unsafe_or_broken_input(expression):
    assert run_tool("calculate", {"expression": expression})[1]


def test_time_tool():
    output, failed = run_tool("get_current_time", {"timezone": "Asia/Tehran"})
    assert not failed and output.endswith("+03:30")
    assert run_tool("get_current_time", {"timezone": "Nowhere/City"})[1]


def test_unknown_tool_is_reported_as_an_error():
    assert run_tool("missing", {})[1]
