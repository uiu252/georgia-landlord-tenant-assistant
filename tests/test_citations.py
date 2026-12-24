from app.tools import check_statute_citations


def test_section_and_subsection_are_present_in_local_text() -> None:
    citations = check_statute_citations(
        "O.C.G.A. 44-7-35(b), 44-7-35(a)(2), and 44-7-34.txt"
    )
    assert [citation.id for citation in citations] == [
        "44-7-35(b)", "44-7-35(a)(2)", "44-7-34"
    ]
    assert all(citation.verified for citation in citations)


def test_referenced_section_is_not_treated_as_an_ingested_statute() -> None:
    citation = check_statute_citations("See 44-7-33.")[0]
    assert not citation.verified
    assert citation.status == "not_in_local_corpus"


def test_nonexistent_local_subsection_and_duplicate() -> None:
    citations = check_statute_citations("44-7-35(z) and 44-7-35(z)")
    assert len(citations) == 1
    assert not citations[0].verified
    assert citations[0].status == "subsection_not_in_local_corpus"


def test_range_checks_intermediate_sections() -> None:
    citations = check_statute_citations("44-7-33 through 44-7-35")
    assert [citation.id for citation in citations] == [
        "44-7-33", "44-7-34", "44-7-35"
    ]
    assert [citation.verified for citation in citations] == [False, True, True]
