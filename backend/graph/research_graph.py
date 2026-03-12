"""
LangGraph Research Graph — Agent 간 흐름을 정의합니다.
"""
from langgraph.graph import StateGraph, END
from graph.state import ResearchState
from agents.planner import planner_node
from agents.search import search_node
from agents.summary import summary_node
from agents.verification import verification_node
from agents.report_writer import report_writer_node
from tools.pdf_exporter import export_to_pdf


def pdf_export_node(state: ResearchState) -> dict:
    """PDF 내보내기 노드"""
    pdf_path = export_to_pdf(
        markdown_text=state["report_markdown"],
        task_id=state["task_id"],
    )
    return {
        "pdf_path": pdf_path,
        "status": "completed",
        "current_agent": "pdf_exporter",
        "progress": 100,
    }


def build_research_graph() -> StateGraph:
    """리서치 워크플로 그래프 빌드"""
    graph = StateGraph(ResearchState)

    # 노드 등록
    graph.add_node("planner", planner_node)
    graph.add_node("search", search_node)
    graph.add_node("summary", summary_node)
    graph.add_node("verification", verification_node)
    graph.add_node("report_writer", report_writer_node)
    graph.add_node("pdf_export", pdf_export_node)

    # 엣지 (순차 흐름)
    graph.set_entry_point("planner")
    graph.add_edge("planner", "search")
    graph.add_edge("search", "summary")
    graph.add_edge("summary", "verification")
    graph.add_edge("verification", "report_writer")
    graph.add_edge("report_writer", "pdf_export")
    graph.add_edge("pdf_export", END)

    return graph.compile()


# 싱글턴 그래프 인스턴스
research_graph = build_research_graph()


async def run_research_stream(topic: str, task_id: str, language: str = "ko", custom_data_text: str = ""):
    """리서치 실행 진입점 (비동기 스트림)"""
    initial_state: ResearchState = {
        "topic": topic,
        "language": language,
        "custom_data_text": custom_data_text,
        "sub_queries": [],
        "search_results": [],
        "summaries": [],
        "verified_facts": [],
        "verification_notes": "",
        "report_markdown": "",
        "report_sections": {},
        "pdf_path": "",
        "status": "planning",
        "current_agent": "planner",
        "progress": 0,
        "errors": [],
        "task_id": task_id,
    }

    async for event in research_graph.astream(initial_state):
        yield event
