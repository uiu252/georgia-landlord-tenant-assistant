from fastapi import FastAPI, Response, status
from pydantic import BaseModel, Field

from app.llm import generate
from app.rag import answer_from_sources
from app.router import classify
from app.tools import StatuteCitation, check_statute_citations

app = FastAPI(title="Georgia Landlord-Tenant Legal Knowledge Assistant")


class QueryRequest(BaseModel):
    query: str


class QueryResponse(BaseModel):
    answer: str
    sources: list[str]
    citations: list[StatuteCitation] = Field(default_factory=list)
    disclaimer: str = "This is not legal advice."


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/query")
async def query(request: QueryRequest, response: Response) -> QueryResponse:
    route = await classify(request.query)

    if route == "tool":
        response.status_code = status.HTTP_501_NOT_IMPLEMENTED
        return QueryResponse(
            answer="Case citation verification is not implemented yet.",
            sources=[],
        )

    if route == "rag":
        answer, sources = await answer_from_sources(request.query)
    else:
        answer = await generate(
            prompt=request.query,
            system=(
                "Respond briefly to greetings and general conversation. "
                "For legal questions, explain that a source-grounded answer is "
                "needed. Do not provide legal conclusions or case citations."
            ),
        )
        sources = []

    return QueryResponse(
        answer=answer, sources=sources, citations=check_statute_citations(answer)
    )
