"""A reopened chat shows a web answer whole: ag-ui-langgraph keeps only an AI message's first text block."""

from langchain_core.messages import AIMessage, HumanMessage

from app.api.routes.threads import _whole_answers

ANSWER = AIMessage([{"type": "text", "text": "I'll search. "}, {"type": "server_tool_use", "id": "s", "name": "web_search"},
                    {"type": "text", "text": "Foundation X ", "citations": [{"url": "u"}]},
                    {"type": "text", "text": "funds health."}], id="a1")


def test_every_text_block_is_joined():
    from ag_ui_langgraph.utils import langchain_messages_to_agui

    out = langchain_messages_to_agui(_whole_answers([HumanMessage("q", id="h1"), ANSWER]))
    assert out[1].content == "I'll search. Foundation X funds health."


def test_a_plain_message_and_a_single_block_are_left_alone():
    one = AIMessage([{"type": "text", "text": "hi"}], id="a2")
    plain = AIMessage("hello", id="a3")
    assert _whole_answers([one, plain]) == [one, plain]


def test_reasoning_blocks_survive():
    thought = AIMessage([{"type": "reasoning", "reasoning": "hm"}, {"type": "text", "text": "a"},
                         {"type": "text", "text": "b"}], id="a4")
    got = _whole_answers([thought])[0].content
    assert got[0]["type"] == "reasoning" and got[1] == {"type": "text", "text": "ab"}
