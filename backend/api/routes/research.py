"""
Research API 라우터 — 리서치 작업 시작 및 상태 조회
"""
import uuid
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from db.database import get_db, ResearchReport
from models.schemas import ResearchRequest, ResearchResponse, TaskStatusResponse
from graph.research_graph import run_research_stream
from api.websocket import notify_progress

router = APIRouter(prefix="/api/research", tags=["research"])
_executor = ThreadPoolExecutor(max_workers=4)


async def run_research_task(task_id: str, topic: str, language: str, custom_data_text: str = ""):
    """백그라운드 리서치 작업 실행 (스트리밍)"""
    from db.database import AsyncSessionLocal

    try:
        final_state = {}
        current_progress = 0

        # 비동기 스트림 처리
        async for event in run_research_stream(topic, task_id, language, custom_data_text):
            for node_name, state_update in event.items():
                if isinstance(state_update, dict):
                    final_state.update(state_update)

                    status = state_update.get("status", "running")
                    progress = state_update.get("progress", current_progress)
                    current_agent = state_update.get("current_agent", node_name)
                    current_progress = progress

                    # WebSocket으로 진행 상황 전송
                    await notify_progress(task_id, {
                        "type": "progress",
                        "task_id": task_id,
                        "status": status,
                        "progress": progress,
                        "current_agent": current_agent,
                    })

        # DB 업데이트
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(ResearchReport).where(ResearchReport.task_id == task_id)
            )
            report = result.scalar_one_or_none()
            if report:
                report.status = "completed"
                report.progress = 100
                report.report_markdown = final_state.get("report_markdown", "")
                report.pdf_path = final_state.get("pdf_path", "")
                report.completed_at = datetime.now(timezone.utc)
                await db.commit()

        await notify_progress(task_id, {
            "type": "completed",
            "task_id": task_id,
            "status": "completed",
            "progress": 100,
            "current_agent": "done",
            "message": "리서치가 완료되었습니다!",
        })

    except Exception as e:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(ResearchReport).where(ResearchReport.task_id == task_id)
            )
            report = result.scalar_one_or_none()
            if report:
                report.status = "failed"
                report.error_message = str(e)
                await db.commit()

        await notify_progress(task_id, {
            "type": "error",
            "task_id": task_id,
            "status": "failed",
            "progress": 0,
            "message": f"오류 발생: {str(e)}",
        })


from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Form, UploadFile, File
from typing import List, Optional
from utils.document_loader import parse_file_content

@router.post("", response_model=ResearchResponse)
async def start_research(
    background_tasks: BackgroundTasks,
    topic: str = Form(...),
    language: str = Form("ko"),
    custom_text: Optional[str] = Form(""),
    files: List[UploadFile] = File(None),
    db: AsyncSession = Depends(get_db),
):
    """리서치 작업 시작 (커스텀 텍스트 및 파일 업로드 지원)"""
    task_id = str(uuid.uuid4())

    # 커스텀 텍스트 병합 (텍스트 박스 + 업로드된 파일 내용)
    combined_custom_text = custom_text.strip() if custom_text else ""
    
    if files:
        for file in files:
            if file.size and file.size > 0:
                file_bytes = await file.read()
                parsed_text = parse_file_content(file.filename, file_bytes)
                combined_custom_text += f"\n\n--- Source: {file.filename} ---\n{parsed_text}"

    # DB에 작업 기록
    report = ResearchReport(
        task_id=task_id,
        topic=topic,
        status="pending",
        progress=0,
    )
    db.add(report)
    await db.commit()

    # 백그라운드 실행
    background_tasks.add_task(
        run_research_task, task_id, topic, language, combined_custom_text
    )

    return ResearchResponse(
        task_id=task_id,
        status="pending",
        message=f"리서치가 시작되었습니다. task_id: {task_id}",
    )


@router.get("/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(
    task_id: str,
    db: AsyncSession = Depends(get_db),
):
    """작업 상태 조회"""
    result = await db.execute(
        select(ResearchReport).where(ResearchReport.task_id == task_id)
    )
    report = result.scalar_one_or_none()

    if not report:
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")

    return TaskStatusResponse(
        task_id=report.task_id,
        topic=report.topic,
        status=report.status,
        progress=report.progress,
        pdf_path=report.pdf_path,
        has_report=bool(report.report_markdown),
        error_message=report.error_message,
        created_at=report.created_at,
        completed_at=report.completed_at,
    )
