import re
from pathlib import Path

from pydantic import BaseModel


STATUTES_DIR = Path(__file__).resolve().parents[1] / "data" / "statutes"
STATUTE_REFERENCE = re.compile(r"\b(\d{1,2}-\d{1,3}-\d{1,4})(?:\.txt|\s*(\([a-z]\)(?:\(\d+\))?))?")


class StatuteCitation(BaseModel):
    id: str
    verified: bool
    status: str
    source: str | None = None


def check_statute_citations(answer: str) -> list[StatuteCitation]:
    """Check section identities and subsection labels against local statute bodies.

    A match establishes local existence only. Claim support needs manual grading.
    A missing match does not establish that a statute does not exist in Georgia law.
    """
    statutes = {}
    for path in sorted(STATUTES_DIR.glob("*.txt")):
        text = path.read_text(encoding="utf-8-sig")
        heading = re.match(r"\s*O\.?C\.?G\.?A\.?\s*§\s*(\d+-\d+-\d+)", text)
        if heading:
            body = text.split("\nHistory", 1)[0]
            statutes[heading.group(1)] = (path.name, body)

    # Expand short section ranges so an unchecked intermediate section cannot hide.
    expanded = re.sub(
        r"(\d+-\d+)-(\d+)\s*(?:through|to|[–—])\s*\1-(\d+)",
        lambda m: ", ".join(
            f"{m[1]}-{number}" for number in range(int(m[2]), int(m[3]) + 1)
        ) if 0 <= int(m[3]) - int(m[2]) <= 100 else m[0],
        answer,
    )
    citations = []
    seen = set()
    for match in STATUTE_REFERENCE.finditer(expanded):
        section, subsection = match.groups()
        identity = section + (subsection or "")
        if identity in seen:
            continue
        seen.add(identity)
        record = statutes.get(section)
        status = "not_in_local_corpus"
        source = None
        if record:
            source, body = record
            status = "found_in_local_corpus"
            if subsection:
                labels = "".join(subsection.split())
                pattern = r"(?m)^\s*" + re.escape(labels[:3])
                if len(labels) > 3:
                    # A nested label must occur within its parent subsection.
                    parent = re.search(pattern + r"(.*?)(?=^\s*\([a-z]\)|\Z)", body, re.S | re.M)
                    found = parent and re.search(
                        r"(?m)^\s*" + re.escape(labels[3:]), parent[1]
                    )
                else:
                    found = re.search(pattern, body)
                if not found:
                    status = "subsection_not_in_local_corpus"
        citations.append(StatuteCitation(
            id=identity, verified=status == "found_in_local_corpus",
            status=status, source=source,
        ))
    return citations


async def verify_citation(citation: str) -> tuple[str, list[str]]:
    """Verify a case citation through CourtListener and return the result and sources."""
    raise NotImplementedError
