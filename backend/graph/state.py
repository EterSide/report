from typing import TypedDict, Annotated
import operator


class SearchResult(TypedDict):
    query: str
    url: str
    title: str
    content: str
    score: float


class Summary(TypedDict):
    query: str
    key_points: list[str]
    data_points: list[str]
    sources: list[str]


class VerifiedFact(TypedDict):
    claim: str
    confidence: float
    sources: list[str]
    contradictions: list[str]


class ResearchState(TypedDict):
    # Input
    topic: str
    language: str  # "ko" or "en"
    custom_data_text: str  # User-provided text or parsed file content

    # Planning
    sub_queries: list[str]

    # Search phase
    search_results: Annotated[list[SearchResult], operator.add]

    # Summary phase
    summaries: Annotated[list[Summary], operator.add]

    # Verification phase
    verified_facts: list[VerifiedFact]
    verification_notes: str

    # Report phase
    report_markdown: str
    report_sections: dict[str, str]

    # Output
    pdf_path: str

    # Metadata
    status: str
    current_agent: str
    progress: int  # 0-100
    errors: Annotated[list[str], operator.add]
    task_id: str
