import asyncio
from unittest.mock import AsyncMock, patch

from app.rag import REFUSAL, answer_from_sources


def test_no_matches_refuses_without_generation() -> None:
    with patch("app.rag.generate", new=AsyncMock()) as complete:
        assert asyncio.run(answer_from_sources("question", chunks=[])) == (REFUSAL, [])
        complete.assert_not_awaited()


def test_generated_refusal_clears_sources() -> None:
    chunks = [{"text": "Unrelated text", "source": "44-7-34.txt"}]
    with patch("app.rag.generate", new=AsyncMock(return_value=REFUSAL)):
        assert asyncio.run(answer_from_sources("question", chunks=chunks)) == (
            REFUSAL, []
        )
