"""
Summary Agent — 검색 결과를 요약하고 핵심 인사이트를 추출합니다.
"""
import json
from collections import defaultdict
from langchain_core.messages import SystemMessage, HumanMessage
from graph.state import ResearchState, Summary
from tools.llm import get_llm
from config import get_settings


SUMMARY_SYSTEM_PROMPT = """You are an expert research analyst. Analyze the provided search results and extract key information.

For each set of search results, provide:
1. key_points: 3-5 most important insights or findings
2. data_points: specific statistics, numbers, dates, or quantitative facts
3. sources: list of source URLs

Respond in the SAME LANGUAGE as the research topic.
Return ONLY valid JSON in this exact format:
{
  "key_points": ["point 1", "point 2", ...],
  "data_points": ["stat 1", "stat 2", ...],
  "sources": ["url1", "url2", ...]
}"""


def summary_node(state: ResearchState) -> dict:
    """검색 결과를 요약하는 노드"""
    settings = get_settings()
    llm = get_llm(temperature=0.2)

    # 쿼리별로 검색 결과 그룹화
    grouped: dict[str, list] = defaultdict(list)
    
    # 커스텀 데이터가 있다면 가장 먼저 평가하도록 추가
    if state.get("custom_data_text"):
        # Context truncation for custom data
        custom_data = state["custom_data_text"][:8000] # Increased slightly, but capped
        grouped["User-Provided Custom Data"] = [{
            "query": "User-Provided Custom Data",
            "url": "User Uploads",
            "title": "User Custom Data",
            "content": custom_data,
            "score": 1.0
        }]

    for result in state["search_results"]:
        grouped[result["query"]].append(result)

    summaries: list[Summary] = []

    for query, results in grouped.items():
        if not results:
            continue

        # 컨텍스트 구성
        context_parts = []
        sources = []
        total_chars = 0
        MAX_CONTEXT_CHARS = 10000

        for r in results[:5]:  # 상위 5개만
            # Truncate individual contents
            content_snippet = r['content'][:600]
            part = f"Title: {r['title']}\nURL: {r['url']}\nContent: {content_snippet}"
            
            # Global truncation safeguard
            if total_chars + len(part) > MAX_CONTEXT_CHARS:
                break
                
            context_parts.append(part)
            sources.append(r["url"])
            total_chars += len(part)

        context = "\n\n---\n\n".join(context_parts)

        messages = [
            SystemMessage(content=SUMMARY_SYSTEM_PROMPT),
            HumanMessage(
                content=f"Research topic: {state['topic']}\n"
                        f"Search query: {query}\n\n"
                        f"Search results:\n{context}"
            ),
        ]

        try:
            response = llm.invoke(messages)
            content = response.content.strip()

            if content.startswith("```"):
                lines = content.split("\n")
                content = "\n".join(lines[1:-1])

            parsed = json.loads(content)
            summary: Summary = {
                "query": query,
                "key_points": parsed.get("key_points", []),
                "data_points": parsed.get("data_points", []),
                "sources": parsed.get("sources", sources),
            }
            summaries.append(summary)

        except Exception as e:
            print(f"Summary parse error for query '{query}': {e}")
            # 파싱 실패 시 기본 요약
            summaries.append({
                "query": query,
                "key_points": [r["content"][:200] for r in results[:2]],
                "data_points": [],
                "sources": sources,
            })

    return {
        "summaries": summaries,
        "status": "verifying",
        "current_agent": "summary",
        "progress": 60,
    }
