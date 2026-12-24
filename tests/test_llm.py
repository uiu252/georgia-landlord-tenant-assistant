import asyncio
import json
from types import SimpleNamespace

import httpx

from app import llm
from app.config import Settings


def test_claude_generation_preserves_prompt_and_system(monkeypatch):
    def respond(request):
        assert request.url == "https://api.anthropic.com/v1/messages"
        assert request.headers["x-api-key"] == "test-key"
        assert json.loads(request.content) == {
            "model": "claude-haiku-5-5",
            "max_tokens": 1024,
            "system": "Use the supplied sources.",
            "messages": [{"role": "user", "content": "Question with evidence"}],
        }
        return httpx.Response(
            200,
            json={"content": [
                {"type": "thinking", "thinking": "ignored"},
                {"type": "text", "text": "Answer with citation."},
            ]},
        )

    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(
        llm, "httpx", SimpleNamespace(
            AsyncClient=lambda **kwargs: httpx.AsyncClient(transport=transport, **kwargs)
        ),
    )
    monkeypatch.setattr(llm, "Settings", lambda: Settings(
        generation_provider="anthropic",
        anthropic_model="claude-haiku-5-5",
        anthropic_api_key="test-key",
    ))
    result = asyncio.run(llm.generate("Question with evidence", "Use the supplied sources."))
    assert result == "Answer with citation."
