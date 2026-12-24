import asyncio
import json
from argparse import ArgumentParser
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from time import perf_counter

import httpx
from openai import AuthenticationError

from app.config import Settings
from app.llm import complete
from app.main import app
from app.tools import STATUTES_DIR, check_statute_citations

EVAL_DIR = Path(__file__).parent
SCOPE = "Limit your answer to Georgia O.C.G.A. §§ 44-7-34 and 44-7-35. "
BASELINE_SYSTEM = (
    "Answer briefly and cite the full statute section and subsection for each claim. "
    "If the specified sections do not support an answer, say 'Not found in the sources.'"
)


async def run_eval(*, pipeline_only: bool = False) -> Path:
    settings = Settings()
    if not (settings.openai_model and settings.openai_api_key and settings.qdrant_url):
        raise ValueError("Set OPENAI_MODEL, OPENAI_API_KEY and QDRANT_URL in .env.")
    provider = settings.generation_provider
    if provider == "anthropic" and not (settings.anthropic_api_key and settings.anthropic_model):
        raise ValueError("Set ANTHROPIC_API_KEY and ANTHROPIC_MODEL in .env.")
    pipeline_model = (
        settings.anthropic_model if provider == "anthropic" else settings.openai_model
    )
    modes = ("pipeline",) if pipeline_only else ("baseline", "pipeline")

    dataset = json.loads((EVAL_DIR / "dataset.json").read_text(encoding="utf-8"))
    if dataset["status"] != "reviewed":
        raise ValueError("Review the answer key before running.")
    for name, digest in dataset["corpus_sha256"].items():
        if sha256((STATUTES_DIR / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Source changed since review: {name}")

    folder = EVAL_DIR / "runs"
    folder.mkdir(exist_ok=True)
    path = folder / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ.jsonl")
    print(f"Saving results to {path}")
    # Call the real FastAPI endpoint locally without starting Uvicorn.
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        with path.open("x", encoding="utf-8") as output:
            for case in dataset["cases"]:
                prompt = SCOPE + case["question"]
                for mode in modes:
                    row = {
                        "id": case["id"], "mode": mode,
                        "model": pipeline_model if mode == "pipeline" else settings.openai_model,
                        "provider": provider if mode == "pipeline" else "openai",
                        "prompt": prompt, "answer": None, "sources": [], "citations": [],
                        "error": None, "grade": "pending",
                    }
                    start = perf_counter()
                    auth_error = None
                    try:
                        if mode == "baseline":
                            answer = await complete(prompt=prompt, system=BASELINE_SYSTEM)
                            row["answer"] = answer
                            row["citations"] = [
                                c.model_dump() for c in check_statute_citations(answer)
                            ]
                        else:
                            response = await client.post("/query", json={"query": prompt})
                            row.update(response.json())
                            response.raise_for_status()
                    except Exception as exc:
                        # Avoid saving credentials or provider response bodies.
                        row["error"] = type(exc).__name__
                        if isinstance(exc, httpx.HTTPStatusError):
                            row["error"] += f" {exc.response.status_code}"
                            if (
                                exc.response.status_code in (401, 403)
                                and exc.request.url.host == "api.anthropic.com"
                            ):
                                auth_error = "Anthropic access failed. Check ANTHROPIC_API_KEY and API permissions."
                        elif isinstance(exc, AuthenticationError):
                            auth_error = "OpenAI authentication failed. Check OPENAI_API_KEY in .env."
                    row["elapsed_seconds"] = round(perf_counter() - start, 4)
                    output.write(json.dumps(row, ensure_ascii=False) + "\n")
                    output.flush()
                    print(case["id"], mode, row["error"] or "saved")
                    if auth_error:
                        raise SystemExit(auth_error)
    return path


if __name__ == "__main__":
    parser = ArgumentParser(description="Run the frozen evaluation.")
    parser.add_argument("--pipeline-only", action="store_true", help="Skip the plain OpenAI baseline.")
    asyncio.run(run_eval(pipeline_only=parser.parse_args().pipeline_only))
