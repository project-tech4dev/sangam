"""A changed-thinking 400 ends the turn in words; it is never resent to the fallback tier."""

from __future__ import annotations

from types import SimpleNamespace

import anthropic
import httpx
import pytest
from langchain_core.messages import HumanMessage

from app.agentkit import middleware as kit


def thinking_400() -> anthropic.BadRequestError:
    """The error as the Anthropic SDK raises it."""
    message = ("messages.47.content.1: `thinking` or `redacted_thinking` blocks in the latest assistant message "
               "cannot be modified. These blocks must remain as they were in the original response.")
    body = {"type": "error", "error": {"type": "invalid_request_error", "message": message}}
    response = httpx.Response(400, json=body, request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"))
    return anthropic.BadRequestError(f"Error code: 400 - {body}", response=response, body=body)


THINKING_400 = thinking_400()


class Model:
    def __init__(self, error):
        self.calls, self.error = 0, error

    def __call__(self, request):
        self.calls += 1
        raise self.error


def _request():
    return SimpleNamespace(messages=[HumanMessage("q")])


def test_a_changed_thinking_refusal_ends_the_turn_once_in_words():
    model = Model(THINKING_400)
    reply = kit.ThinkingRefusal().wrap_model_call(_request(), model)
    assert reply.result[0].content == kit.THINKING_LOST and model.calls == 1


async def test_the_async_path_does_too():
    model = Model(THINKING_400)

    async def handler(request):
        return model(request)

    reply = await kit.ThinkingRefusal().awrap_model_call(_request(), handler)
    assert reply.result[0].content == kit.THINKING_LOST


@pytest.mark.parametrize("error", [RuntimeError("overloaded"), RuntimeError(str(THINKING_400))])
def test_anything_else_goes_on_to_the_fallback(error):
    with pytest.raises(RuntimeError):
        kit.ThinkingRefusal().wrap_model_call(_request(), Model(error))


def test_ask_runs_it_inside_the_fallback(monkeypatch):
    from app.ask.agent import build_agent
    from app.core.config import get_settings

    seen = {}
    monkeypatch.setattr("app.ask.agent.create_deep_agent",
                        lambda **kw: seen.update(kw) or SimpleNamespace(with_config=lambda c: None))
    settings = get_settings().model_copy(update={"model": "anthropic:claude-opus-5-5",
                                                 "research_model": "anthropic:claude-sonnet-5-5"})
    build_agent(settings, None)
    kinds = [type(m).__name__ for m in seen["middleware"]]
    assert kinds.index("ModelFallbackMiddleware") < kinds.index("ThinkingRefusal")
