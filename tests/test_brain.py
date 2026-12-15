# test_brain.py - the brain's setup, using a fake Gemini (no key or internet needed).
from types import SimpleNamespace

import pytest

import brain
import kale
import memory
import settings
import tools


class FakeChat:
    def __init__(self, reply="Sorted."):
        self.sent = []
        self.reply = reply

    def send_message(self, message):
        self.sent.append(message)
        return SimpleNamespace(text=self.reply)


@pytest.fixture
def fake_gemini(monkeypatch):
    made = {}

    class FakeClient:
        def __init__(self):
            self.chats = SimpleNamespace(create=self.create)

        def create(self, model, config):
            made["model"], made["config"] = model, config
            made["chat"] = FakeChat()
            return made["chat"]

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(brain.genai, "Client", FakeClient)
    monkeypatch.setattr(brain, "_chat", None)
    return made


def test_brain_settings(fake_gemini):
    memory.add_fact("Lloyd plays rugby")
    assert brain.think("alright") == "Sorted."
    config = fake_gemini["config"]
    assert fake_gemini["model"] == settings.MODEL
    assert config.thinking_config.thinking_level.value.lower() == "low"
    assert tools.remember in config.tools and tools.get_schedule in config.tools
    assert "patient" in config.system_instruction and "remember()" in config.system_instruction
    assert "Lloyd plays rugby" in config.system_instruction


def test_brain_is_told_the_open_window(fake_gemini, monkeypatch):
    monkeypatch.setattr(brain.activity, "current", lambda: "code: kale.py")
    brain.think("what am I working on?")
    assert fake_gemini["chat"].sent[0].startswith("[Lloyd currently has this window open: code: kale.py]")


def test_no_key_goes_offline_instead_of_crashing(monkeypatch, capsys):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setattr(brain, "_chat", None)
    assert kale.answer("who are you") == "I'm Kale, Mk1. Still learning."
    assert "no Gemini API key" in capsys.readouterr().out


def test_every_exchange_is_remembered(fake_gemini):
    kale.answer("my micro econ exam is on the 20th")
    assert memory.recent_exchanges(1)[0]["you"] == "my micro econ exam is on the 20th"


def test_real_sdk_runs_a_tool_and_answers(monkeypatch):
    """Uses the real Gemini library, all the way down to its internet connection,
    with only Google's server faked: Gemini 'asks' for remember(), Kale runs it,
    sends the result back, and gets the final answer."""
    import gc
    import json

    import httpx2
    sent = []

    def fake_google(transport, request):
        sent.append(json.loads(request.content))
        if len(sent) == 1:
            part = {"functionCall": {"name": "remember", "args": {"fact": "Lloyd has rugby on Tuesdays"}}}
        else:
            part = {"text": "Noted."}
        body = {"candidates": [{"content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}]}
        return httpx2.Response(200, json=body, request=request)

    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", fake_google)
    monkeypatch.setattr(brain, "_chat", None)
    brain._chat = brain._start_chat()
    gc.collect()  # the bug Lloyd hit: Python tidied away the connection here
    assert brain.think("I've got rugby on Tuesdays") == "Noted."
    names = [d["name"] for d in sent[0]["tools"][0]["functionDeclarations"]]
    assert names == [t.__name__ for t in tools.BRAIN_TOOLS]
    thinking = sent[0]["generationConfig"]["thinkingConfig"]
    assert "LOW" in (thinking.get("thinkingLevel"), thinking.get("thinking_level"))
    assert "functionResponse" in json.dumps(sent[1]["contents"][-1])
    assert memory.load_facts()[0]["fact"] == "Lloyd has rugby on Tuesdays"


def test_every_brain_tool_has_instructions():
    # Gemini reads each tool's docstring to know when to use it
    for tool in tools.BRAIN_TOOLS:
        assert tool.__doc__ and len(tool.__doc__) > 15, tool.__name__
