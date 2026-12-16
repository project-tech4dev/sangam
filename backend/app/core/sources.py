"""Where a fact came from, in the words a person reads; the codes stay in the database."""

SOURCE_WORDS: dict[str, str] = {
    "registry": "government registry",
    "manual_check": "manual check",
    "org_document": "the organisation's own document",
    "funder": "the funder",
    "staff_dataset": "Sangam vetted sources",
    "prior_research": "earlier research",
    "aggregator": "a directory site",
    "seed": "Sangam's starter data",
}


def source_words(code: str | None) -> str:
    return SOURCE_WORDS.get(code or "", "another source")
