# Multi-Agent Research System

> 여러 AI Agent가 역할 분담해서 깊이 있는 리포트를 자동 생성하는 시스템

## 아키텍처

```
사용자 입력 → [Planner] → [Search] → [Summary] → [Verification] → [Report Writer] → PDF
```

| Agent | 역할 | 기술 |
|-------|------|------|
| 🧠 Planner | 서브 쿼리 계획 | OpenAI GPT |
| 🔍 Search | 웹 검색 | Tavily API |
| 📝 Summary | 결과 요약 | OpenAI GPT |
| ✅ Verification | 사실 검증 | OpenAI GPT |
| 📊 Report Writer | 리포트 작성 | OpenAI GPT |
| 📄 PDF Export | PDF 생성 | WeasyPrint |

## 설치 & 실행

### 1. .env 파일 설정

```bash
copy .env.example .env
# .env 파일을 열고 API 키 입력
```

**.env 파일 내용:**
```env
OPENAI_API_KEY=sk-your-key-here
TAVILY_API_KEY=tvly-your-key-here
```

### 2. 백엔드 실행

```bash
# 가상환경 생성 (최초 1회)
python -m venv .venv
.venv\Scripts\activate

# 패키지 설치
pip install -r backend/requirements.txt

# 서버 실행
cd backend
python -m uvicorn api.main:app --reload --port 8000
```

### 3. 프론트엔드 실행

```bash
cd frontend
npm install   # 최초 1회
npm run dev
```

브라우저에서 http://localhost:5173 접속

### API 문서 (Swagger)
http://localhost:8000/docs

## 프로젝트 구조

```
multi-agent/
├── backend/
│   ├── agents/          # 5개 Agent 구현
│   │   ├── planner.py
│   │   ├── search.py
│   │   ├── summary.py
│   │   ├── verification.py
│   │   └── report_writer.py
│   ├── graph/
│   │   ├── state.py          # LangGraph 공유 State
│   │   └── research_graph.py # 메인 그래프
│   ├── tools/
│   │   └── pdf_exporter.py   # PDF 생성
│   ├── api/
│   │   ├── main.py           # FastAPI 앱
│   │   ├── routes/           # API 엔드포인트
│   │   └── websocket.py      # 실시간 스트리밍
│   └── requirements.txt
└── frontend/            # React + Vite UI
```

## API Endpoints

| Method | Endpoint | 설명 |
|--------|----------|------|
| POST | `/api/research` | 리서치 시작 |
| GET | `/api/research/{id}` | 상태 조회 |
| WS | `/ws/research/{id}` | 실시간 진행 |
| GET | `/api/reports` | 이력 목록 |
| GET | `/api/reports/{id}/pdf` | PDF 다운로드 |
