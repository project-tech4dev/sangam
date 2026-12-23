"""A refusal from Claude goes to the next tier, and ends in words when that refuses too."""

from types import SimpleNamespace

import pytest
from deepagents import create_deep_agent
from langchain_core.exceptions import ModelRefusalError
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from app.agentkit import middleware as kit


class Fake(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def model(answer: str | None) -> Fake:
    """Answers `answer`, or refuses the way Anthropic does when it is None."""
    stop = "refusal" if answer is None else "end_turn"
    reply = AIMessage(answer or "", response_metadata={"stop_reason": stop, "model_provider": "anthropic"})
    return Fake(messages=iter([reply]))


@pytest.mark.parametrize(
    ("spare", "expected"),
    [("the second tier's answer", "the second tier's answer"), (None, kit.REFUSED)],
)
async def test_a_refusal_tries_the_next_tier_then_answers_in_words(monkeypatch, spare, expected):
    monkeypatch.setattr(kit, "resolve_model", lambda spec: model(spare))
    agent = create_deep_agent(model=model(None), tools=[], middleware=[kit.RefusalInWords(), *kit.fallback("a", "b")])
    out = await agent.ainvoke({"messages": [("user", "hi")]})
    assert out["messages"][-1].text == expected


def test_a_refusal_with_no_other_tier_is_answered_in_words():
    agent = create_deep_agent(model=model(None), tools=[], middleware=[kit.RefusalInWords()])
    assert agent.invoke({"messages": [("user", "hi")]})["messages"][-1].text == kit.REFUSED


def test_a_helper_agent_raises_so_its_caller_knows_it_failed(monkeypatch):
    monkeypatch.setattr(kit, "resolve_model", lambda spec: model(None))
    agent = create_deep_agent(model=model(None), tools=[], middleware=kit.fallback("a", "b"))
    with pytest.raises(ModelRefusalError):
        agent.invoke({"messages": [("user", "hi")]})


@pytest.mark.parametrize(
    ("module", "build"),
    [("app.ask.agent", "build_agent"), ("app.ingest.agent", "build_ingest_agent"),
     ("app.proposals.agent", "build_proposal_agent")],
)
def test_each_chat_agent_answers_a_refusal_outside_its_fallback_and_no_subagent_does(monkeypatch, module, build):
    from importlib import import_module

    from app.core.config import get_settings

    seen = {}
    monkeypatch.setattr(f"{module}.create_deep_agent",
                        lambda **kw: seen.update(kw) or SimpleNamespace(with_config=lambda c: None))
    settings = get_settings().model_copy(update={"model": "anthropic:claude-opus-5-5",
                                                 "research_model": "anthropic:claude-sonnet-5-5"})
    getattr(import_module(module), build)(settings, None)
    kinds = [type(m).__name__ for m in seen["middleware"]]
    assert kinds.index("RefusalInWords") < kinds.index("ModelFallbackMiddleware")
    for spec in seen.get("subagents") or []:
        assert "RefusalInWords" not in [type(m).__name__ for m in spec.get("middleware", [])]
