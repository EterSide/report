"""
Search Agent — DuckDuckGo로 웹 검색을 수행합니다. (API 키 불필요)
"""
import concurrent.futures
from duckduckgo_search import DDGS
from graph.state import ResearchState, SearchResult
from config import get_settings


def _search_single_query(query: str, max_results: int) -> list[SearchResult]:
    """단일 쿼리에 대한 검색을 수행합니다."""
    local_results = []
    try:
        with DDGS() as ddgs:
            results = ddgs.text(
                query,
                max_results=max_results,
                region="wt-wt",
                safesearch="off",
            )
            for r in results:
                local_results.append({
                    "query": query,
                    "url": r.get("href", ""),
                    "title": r.get("title", ""),
                    "content": r.get("body", ""),
                    "score": 1.0,
                })
    except Exception as e:
        print(f"Search error for query '{query}': {e}")
    return local_results


def search_node(state: ResearchState) -> dict:
    """DuckDuckGo로 각 서브 쿼리를 병렬 검색하는 노드"""
    settings = get_settings()
    all_results: list[SearchResult] = []

    # ThreadPoolExecutor를 사용하여 병렬 검색 수행 (최대 5개 스레드)
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        future_to_query = {
            executor.submit(_search_single_query, query, settings.max_search_results): query
            for query in state["sub_queries"]
        }
        
        for future in concurrent.futures.as_completed(future_to_query):
            query = future_to_query[future]
            try:
                results = future.result()
                all_results.extend(results)
            except Exception as e:
                print(f"Unhandled exception during search for '{query}': {e}")

    return {
        "search_results": all_results,
        "status": "summarizing",
        "current_agent": "search",
        "progress": 35,
    }
