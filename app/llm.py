import asyncio

import httpx
from openai import AsyncOpenAI

from app.config import Settings


async def complete(prompt: str, system: str) -> str:
    settings = Settings()
    if not settings.openai_api_key or not settings.openai_model:
        raise ValueError("Set OPENAI_API_KEY and OPENAI_MODEL.")

    async with AsyncOpenAI(
        api_key=settings.openai_api_key,
        timeout=settings.llm_timeout_seconds,
        max_retries=0,
    ) as client:
        async with asyncio.timeout(settings.llm_timeout_seconds):
            response = await client.responses.create(
                model=settings.openai_model,
                max_output_tokens=1024,
                instructions=system,
                input=prompt,
            )

    return response.output_text


async def generate(prompt: str, system: str) -> str:
    """Generate the final answer using the configured provider."""
    settings = Settings()
    if settings.generation_provider == "openai":
        return await complete(prompt=prompt, system=system)
    if not settings.anthropic_api_key or not settings.anthropic_model:
        raise ValueError("Set ANTHROPIC_API_KEY and ANTHROPIC_MODEL.")

    async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds) as client:
        async with asyncio.timeout(settings.llm_timeout_seconds):
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": settings.anthropic_api_key,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": settings.anthropic_model,
                    "max_tokens": 1024,
                    "system": system,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            response.raise_for_status()
    answer = "".join(
        block["text"] for block in response.json()["content"] if block["type"] == "text"
    )
    if not answer.strip():
        raise ValueError("Claude returned no answer text.")
    return answer
