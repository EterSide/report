"""
Reports API 라우터 — 리포트 이력 조회 및 다운로드
"""
import os
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from db.database import get_db, ResearchReport
from models.schemas import ReportListItem
import markdown as md

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("", response_model=list[ReportListItem])
async def list_reports(
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """리포트 이력 목록 조회"""
    result = await db.execute(
        select(ResearchReport)
        .order_by(desc(ResearchReport.created_at))
        .limit(limit)
    )
    reports = result.scalars().all()

    return [
        ReportListItem(
            task_id=r.task_id,
            topic=r.topic,
            status=r.status,
            created_at=r.created_at,
            has_pdf=bool(r.pdf_path and os.path.exists(r.pdf_path)),
        )
        for r in reports
    ]


@router.get("/{task_id}/markdown")
async def get_report_markdown(
    task_id: str,
    db: AsyncSession = Depends(get_db),
):
    """리포트 Markdown 원문 반환"""
    result = await db.execute(
        select(ResearchReport).where(ResearchReport.task_id == task_id)
    )
    report = result.scalar_one_or_none()

    if not report or not report.report_markdown:
        raise HTTPException(status_code=404, detail="리포트를 찾을 수 없습니다.")

    return {"task_id": task_id, "topic": report.topic, "markdown": report.report_markdown}


@router.get("/{task_id}/html", response_class=HTMLResponse)
async def get_report_html(
    task_id: str,
    db: AsyncSession = Depends(get_db),
):
    """리포트를 HTML로 변환하여 반환"""
    result = await db.execute(
        select(ResearchReport).where(ResearchReport.task_id == task_id)
    )
    report = result.scalar_one_or_none()

    if not report or not report.report_markdown:
        raise HTTPException(status_code=404, detail="리포트를 찾을 수 없습니다.")

    html_body = md.markdown(
        report.report_markdown,
        extensions=["extra", "toc", "nl2br"],
    )
    return f"<html><body style='max-width:800px;margin:40px auto;font-family:sans-serif;line-height:1.8'>{html_body}</body></html>"


@router.get("/{task_id}/pdf")
async def download_report_pdf(
    task_id: str,
    db: AsyncSession = Depends(get_db),
):
    """PDF 파일 다운로드"""
    result = await db.execute(
        select(ResearchReport).where(ResearchReport.task_id == task_id)
    )
    report = result.scalar_one_or_none()

    if not report:
        raise HTTPException(status_code=404, detail="리포트를 찾을 수 없습니다.")

    if not report.pdf_path or not os.path.exists(report.pdf_path):
        raise HTTPException(status_code=404, detail="PDF 파일을 찾을 수 없습니다.")

    return FileResponse(
        path=report.pdf_path,
        media_type="application/pdf",
        filename=f"research_report_{task_id[:8]}.pdf",
    )


@router.delete("/{task_id}")
async def delete_report(
    task_id: str,
    db: AsyncSession = Depends(get_db),
):
    """리포트 삭제"""
    result = await db.execute(
        select(ResearchReport).where(ResearchReport.task_id == task_id)
    )
    report = result.scalar_one_or_none()

    if not report:
        raise HTTPException(status_code=404, detail="리포트를 찾을 수 없습니다.")

    # PDF 파일 삭제
    if report.pdf_path and os.path.exists(report.pdf_path):
        os.remove(report.pdf_path)

    await db.delete(report)
    await db.commit()

    return {"message": "리포트가 삭제되었습니다."}
