"""
Planner Agent — 리서치 주제를 분석하고 서브 쿼리를 생성합니다.
"""
from typing import List
from pydantic import BaseModel, Field
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.output_parsers import PydanticOutputParser
from tenacity import retry, stop_after_attempt, wait_exponential
from graph.state import ResearchState
from tools.llm import get_llm
from config import get_settings


class SubQueries(BaseModel):
    queries: List[str] = Field(description="List of distinct search queries.")


PLANNING_SYSTEM_PROMPT = """You are an expert research planner. Your job is to break down a research topic into specific, targeted search queries that will help gather comprehensive information.

Given a research topic, generate {max_queries} distinct search queries that:
1. Cover different aspects of the topic
2. Are specific enough to return relevant results
3. Together provide comprehensive coverage

CRITICAL STRATEGY FOR FUTURE EVENTS:
If the topic is about an upcoming or future event (e.g., "2026 WBC", "Future technology 2030"):
- Do NOT just search for the event name. Data might not exist yet.
- Search for "current preparations", "qualifications", "historical comparisons (like 2023 WBC)", "expert predictions", "roster projections", and "stated goals/strategies". 
- Generate queries that investigate the *current status leading up to the event*.

{format_instructions}

If the topic is in Korean, generate queries in both Korean and English for better coverage."""


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _generate_queries_with_retry(messages, parser, llm) -> SubQueries:
    response = llm.invoke(messages)
    return parser.parse(response.content)


def planner_node(state: ResearchState) -> dict:
    """서브 리서치 쿼리를 계획하는 노드"""
    settings = get_settings()
    llm = get_llm(temperature=0.3)
    parser = PydanticOutputParser(pydantic_object=SubQueries)

    system_prompt = PLANNING_SYSTEM_PROMPT.format(
        max_queries=settings.max_sub_queries,
        format_instructions=parser.get_format_instructions()
    )

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(
            content=f"Research topic: {state['topic']}\n\n"
                    f"User Provided Custom Context:\n{state.get('custom_data_text', '')[:1500]}"
        ),
    ]

    try:
        parsed_result = _generate_queries_with_retry(messages, parser, llm)
        sub_queries = parsed_result.queries
    except Exception as e:
        print(f"Planner failed to generate queries: {e}")
        # Fallback to simple queries if parsing/retries fail completely
        sub_queries = [f"{state['topic']} overview", f"{state['topic']} details"]

    return {
        "sub_queries": sub_queries[:settings.max_sub_queries],
        "status": "searching",
        "current_agent": "planner",
        "progress": 10,
    }
