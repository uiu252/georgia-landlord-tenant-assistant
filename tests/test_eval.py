import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from openai import AuthenticationError

from app import main
from eval import run_eval as runner


def test_runner_keeps_failures_and_uses_same_questions(tmp_path, monkeypatch):
    data = (runner.EVAL_DIR / "dataset.json").read_bytes()
    (tmp_path / "dataset.json").write_bytes(data)
    monkeypatch.setattr(runner, "EVAL_DIR", tmp_path)
    monkeypatch.setattr(runner, "Settings", lambda: SimpleNamespace(
        openai_model="mock", openai_api_key="mock", qdrant_url="mock", generation_provider="openai"
    ))
    baseline, pipeline = [], []

    async def complete(prompt, system):
        baseline.append(prompt)
        if len(baseline) == 1:
            raise TimeoutError("private details")
        return "44-7-35(b)"

    async def classify(query):
        pipeline.append(query)
        return "rag"

    async def answer(query):
        return "44-7-35(b)", ["44-7-35.txt"]

    monkeypatch.setattr(runner, "complete", complete)
    monkeypatch.setattr(main, "classify", classify)
    monkeypatch.setattr(main, "answer_from_sources", answer)
    path = asyncio.run(runner.run_eval())
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert baseline == pipeline == [
        runner.SCOPE + case["question"] for case in json.loads(data)["cases"]
    ]
    assert len(rows) == 80
    assert rows[0]["error"] == "TimeoutError"
    assert rows[1]["sources"] == ["44-7-35.txt"]
    assert all(r["grade"] == "pending" for r in rows)
    assert all(r["citations"][0]["verified"] and not r["error"] for r in rows[1:])


def test_runner_stops_after_authentication_failure(tmp_path, monkeypatch):
    (tmp_path / "dataset.json").write_bytes(
        (runner.EVAL_DIR / "dataset.json").read_bytes()
    )
    monkeypatch.setattr(runner, "EVAL_DIR", tmp_path)
    monkeypatch.setattr(runner, "Settings", lambda: SimpleNamespace(
        openai_model="mock", openai_api_key="mock", qdrant_url="mock", generation_provider="openai"
    ))

    async def complete(prompt, system):
        response = httpx.Response(
            401, request=httpx.Request("POST", "https://api.openai.com/v1/responses")
        )
        raise AuthenticationError("private details", response=response, body=None)

    monkeypatch.setattr(runner, "complete", complete)
    with pytest.raises(SystemExit, match="OpenAI authentication failed"):
        asyncio.run(runner.run_eval())
    path = next((tmp_path / "runs").glob("*.jsonl"))
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 1
    assert rows[0]["error"] == "AuthenticationError"
