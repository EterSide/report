"""
Verification Agent — 수집된 사실을 교차 검증하고 신뢰도를 평가합니다.
"""
from typing import List, Optional
from pydantic import BaseModel, Field
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.output_parsers import PydanticOutputParser
from tenacity import retry, stop_after_attempt, wait_exponential
from graph.state import ResearchState, VerifiedFact
from tools.llm import get_llm
from config import get_settings


class VerifiedFactModel(BaseModel):
    claim: str = Field(description="The specific factual claim.")
    confidence: float = Field(description="Confidence score between 0.0 and 1.0.")
    sources: List[str] = Field(description="List of URLs supporting this claim.")
    contradictions: List[str] = Field(description="List of any contradicting information found.")

class VerificationOutput(BaseModel):
    verified_facts: List[VerifiedFactModel] = Field(description="List of verified facts.")
    verification_notes: str = Field(description="Overall notes about data quality and reliability.")


VERIFICATION_SYSTEM_PROMPT = """You are a critical fact-checker and research validator.

Review all the summarized research findings and:
1. Identify the key claims and facts
2. Check for contradictions between different sources
3. Assign a confidence score (0.0 to 1.0) to each claim based on:
    - Number of sources supporting it
   - Consistency across sources
   - Specificity and verifiability
   - FOR FUTURE/UPCOMING EVENTS: Treat expert predictions, organizational goals, qualifications, historical comparisons, and current preparation statuses as valid 'facts' to extract, rather than rejecting them. Set confidence based on the reliability of the prediction or source.

Respond in the SAME LANGUAGE as the research topic.

{format_instructions}"""


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _generate_verification_with_retry(messages, parser, llm) -> VerificationOutput:
    response = llm.invoke(messages)
    return parser.parse(response.content)


def verification_node(state: ResearchState) -> dict:
    """사실 검증 노드"""
    settings = get_settings()
    llm = get_llm(temperature=0.1)
    parser = PydanticOutputParser(pydantic_object=VerificationOutput)

    # 모든 요약 정리
    summaries_text = ""
    for i, summary in enumerate(state["summaries"], 1):
        summaries_text += f"\n### Query {i}: {summary['query']}\n"
        summaries_text += "**Key Points:**\n"
        for pt in summary["key_points"]:
            summaries_text += f"- {pt}\n"
        summaries_text += "**Data Points:**\n"
        for dp in summary["data_points"]:
            summaries_text += f"- {dp}\n"
        summaries_text += f"**Sources:** {', '.join(summary['sources'][:3])}\n"

    system_prompt = VERIFICATION_SYSTEM_PROMPT.format(
        format_instructions=parser.get_format_instructions()
    )

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(
            content=f"Research topic: {state['topic']}\n\n"
                    f"Research summaries to verify:\n{summaries_text}"
        ),
    ]

    try:
        parsed_result = _generate_verification_with_retry(messages, parser, llm)
        verified_facts: list[VerifiedFact] = [
            {
                "claim": f.claim,
                "confidence": f.confidence,
                "sources": f.sources,
                "contradictions": f.contradictions,
            }
            for f in parsed_result.verified_facts
        ]
        verification_notes = parsed_result.verification_notes

    except Exception as e:
        print(f"Verification failed to generate structured output: {e}")
        # 파싱 실패 시 기본값
        all_points = []
        all_sources = []
        for s in state["summaries"]:
            all_points.extend(s["key_points"])
            all_sources.extend(s["sources"])

        verified_facts = [
            {"claim": pt, "confidence": 0.7, "sources": all_sources[:2], "contradictions": []}
            for pt in all_points[:10]
        ]
        verification_notes = "Automated verification completed (Fallback mode)."

    return {
        "verified_facts": verified_facts,
        "verification_notes": verification_notes,
        "status": "writing",
        "current_agent": "verification",
        "progress": 75,
    }
