"""
Report Writer Agent — 검증된 정보를 바탕으로 최종 리포트를 작성합니다.
"""
from datetime import datetime
from langchain_core.messages import SystemMessage, HumanMessage
from graph.state import ResearchState
from tools.llm import get_llm
from config import get_settings
from api.websocket import notify_progress


REPORT_SYSTEM_PROMPT = """You are an expert research report writer. Create a highly detailed, comprehensive, and visually rich research report based on the verified findings.

The report must follow this EXACT structure and include every requested element:
1. **Executive Summary** (2-3 paragraphs high-level overview)
2. **Fact-Checking & Confidence Matrix** (A markdown table summarizing the top facts, their confidence scores (🟢/🟡/🔴), the number of sources, and any conflicting viewpoints)
3. **Key Findings & Deep Analysis** (Organized deeply by topic/theme with extensive details, background analysis, and thorough explanations)
4. **Data & Statistics** (All quantitative findings detailed out)
5. **Visualizations / Charts** (Create exactly 2-3 data charts based on the quantitative findings using QuickChart API links. Example: `![Chart](https://quickchart.io/chart?c={{type:'bar',data:{{labels:['A','%20B'],datasets:[{{data:[1]}}]}}}})`) CRITICAL: The URL inside `()` MUST NOT contain any spaces or parentheses `()`. Replace spaces with `%20`. Do not use line breaks. Parentheses inside the URL string will break the markdown image!
6. **Stance & Sentiment Analysis** (Analyze the contrasting views, positives vs. negatives, and the general sentiment around the topic based on sources)
7. **Timeline of Events** (A chronological markdown table or list detailing the history, key milestones, or timeline relevant to the topic)
8. **Structural Diagram / Mindmap** (Use `mermaid` markdown code block to create a visual diagram or mind map of how the sub-topics connect. Example: ```mermaid\n graph TD\n A-->B\n```)
9. **Conclusion & Implications** (Extensive implications, forward-looking insights, so what?)
10. **Key Glossary of Terms** (A list explaining 3-5 technical, specialized, or crucial terms used in the report)
11. **References** (All sources with titles)

Guidelines:
- Write in the SAME LANGUAGE as the research topic.
- Be factual, objective, and cite confidence levels when relevant.
- Use clear headings with markdown formatting (##, ###).
- **Length Requirement**: Minimum 2500-3000 words. Expand into deep analysis, background, implications, and detailed breakdowns of data. Do not skimp on content.
- **Missing Data Strategy**: If explicit data is missing (e.g., for future events like "2026 WBC"), DO NOT simply state "there is no data" or "it is impossible to predict". Instead, you MUST provide a reasoned forecast, analyze historical precedents (e.g., past WBCs), evaluate the current environment or preparations, and build logical hypotheses. Fill the void with deep expert analysis and structural comparisons.
- Do NOT include a title at the very top (it will be added separately)."""


async def report_writer_node(state: ResearchState) -> dict:
    """최종 리포트를 작성하는 노드 (스트리밍 지원)"""
    settings = get_settings()
    llm = get_llm(temperature=0.4)
    task_id = state.get("task_id", "unknown_task")

    # 검증된 사실 정리
    facts_text = ""
    all_sources = []
    
    # Context Truncation Safeguard
    MAX_FACTS = 30
    
    for i, fact in enumerate(state["verified_facts"][:MAX_FACTS], 1):
        confidence_emoji = "🟢" if fact["confidence"] >= 0.8 else "🟡" if fact["confidence"] >= 0.6 else "🔴"
        facts_text += f"{i}. {confidence_emoji} (신뢰도: {fact['confidence']:.0%}) {fact['claim']}\n"
        all_sources.extend(fact["sources"])
        if fact["contradictions"]:
            facts_text += f"   ⚠️ 주의: {'; '.join(fact['contradictions'])}\n"

    # 데이터 포인트 정리
    data_points_text = ""
    for summary in state["summaries"]:
        for dp in summary["data_points"]:
            data_points_text += f"- {dp}\n"

    # 고유 출처 정리 (최대 20개 허용)
    unique_sources = list(dict.fromkeys(all_sources))
    clean_sources = []
    for s in unique_sources[:20]:
        if "System:" not in s and s.startswith("http"):
            clean_sources.append(s)

    messages = [
        SystemMessage(content=REPORT_SYSTEM_PROMPT),
        HumanMessage(
            content=f"Research Topic: {state['topic']}\n\n"
                    f"Verified Facts:\n{facts_text[:6000]}\n\n"
                    f"Data Points:\n{data_points_text[:3000]}\n\n"
                    f"Verification Notes: {state.get('verification_notes', '')[:1000]}\n\n"
                    f"Sources: {', '.join(clean_sources)}"
        ),
    ]

    report_body = ""
    
    # Async Streaming
    try:
        async for chunk in llm.astream(messages):
            if chunk.content:
                report_body += chunk.content
                # 실시간으로 클라이언트에게 청크 전송
                await notify_progress(task_id, {
                    "type": "stream",
                    "task_id": task_id,
                    "chunk": chunk.content
                })
    except Exception as e:
        print(f"Streaming error in report_writer: {e}")
        # fallback if astream fails
        response = await llm.ainvoke(messages)
        report_body = response.content.strip()

    # 전체 리포트 구성 (헤더 및 참고문헌 추가)
    now = datetime.now().strftime("%Y년 %m월 %d일")
    report_markdown = f"# {state['topic']}\n\n"
    report_markdown += f"*리서치 리포트 | 생성일: {now}*\n\n"
    report_markdown += "---\n\n"
    report_markdown += report_body
    report_markdown += "\n\n---\n\n"
    report_markdown += "## 참고문헌\n\n"
    
    for i, url in enumerate(clean_sources, 1):
        report_markdown += f"{i}. {url}\n"

    return {
        "report_markdown": report_markdown,
        "status": "exporting",
        "current_agent": "report_writer",
        "progress": 90,
    }
