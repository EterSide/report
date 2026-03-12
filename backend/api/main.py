"""
FastAPI 메인 앱 — 모든 라우터를 등록하고 서버를 시작합니다.
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os

from db.database import init_db
from api.routes.research import router as research_router
from api.routes.reports import router as reports_router
from api.websocket import get_websocket_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 시작: DB 초기화
    await init_db()
    os.makedirs("reports", exist_ok=True)
    yield
    # 종료 시 정리 작업 (필요 시)


app = FastAPI(
    title="Multi-Agent Research System",
    description="여러 AI Agent가 협업하여 깊이 있는 리서치 리포트를 자동 생성합니다.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "http://localhost:80"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 라우터 등록
app.include_router(research_router)
app.include_router(reports_router)
app.include_router(get_websocket_router())


@app.get("/")
async def root():
    return {
        "message": "Multi-Agent Research System API",
        "docs": "/docs",
        "version": "1.0.0",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
