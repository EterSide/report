import { useState, useEffect, useRef, useCallback } from 'react'
import './index.css'

const API_BASE = 'http://localhost:8000'
const WS_BASE = 'ws://localhost:8000'

// ─── Types ────────────────────────────────────────────────────────────────────

interface ResearchTask {
  task_id: string
  topic: string
  status: string
  progress: number
  current_agent?: string
  has_report?: boolean
  pdf_path?: string
  error_message?: string
  created_at: string
  completed_at?: string
}

interface ReportItem {
  task_id: string
  topic: string
  status: string
  created_at: string
  has_pdf: boolean
}

interface Toast {
  id: number
  message: string
  type: 'success' | 'error' | 'info'
}

// ─── Agent Definitions ────────────────────────────────────────────────────────

const AGENTS = [
  { id: 'planner',       icon: '🧠', name: 'Planner',       desc: '쿼리 수립' },
  { id: 'search',        icon: '🔍', name: 'Search',         desc: '웹 검색' },
  { id: 'summary',       icon: '📝', name: 'Summary',        desc: '요약 분석' },
  { id: 'verification',  icon: '✅', name: 'Verification',   desc: '사실 검증' },
  { id: 'report_writer', icon: '📊', name: 'Report Writer',  desc: '리포트 작성' },
  { id: 'pdf_exporter',  icon: '📄', name: 'PDF Export',     desc: 'PDF 생성' },
]

const AGENT_ORDER = AGENTS.map(a => a.id)

function agentDoneIndex(currentAgent: string | undefined): number {
  if (!currentAgent || currentAgent === 'done') return AGENTS.length
  return AGENT_ORDER.indexOf(currentAgent)
}

// ─── Toast Hook ───────────────────────────────────────────────────────────────

function useToast() {
  const [toasts, setToasts] = useState<Toast[]>([])
  const add = useCallback((message: string, type: Toast['type'] = 'info') => {
    const id = Date.now()
    setToasts(prev => [...prev, { id, message, type }])
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), 4000)
  }, [])
  return { toasts, add }
}

// ─── Main App ─────────────────────────────────────────────────────────────────

export default function App() {
  const [page, setPage] = useState<'research' | 'history'>('research')
  const { toasts, add: addToast } = useToast()

  // Research state
  const [topic, setTopic] = useState('')
  const [language, setLanguage] = useState('ko')
  const [customText, setCustomText] = useState('')
  const [files, setFiles] = useState<File[]>([])
  const [loading, setLoading] = useState(false)
  const [taskId, setTaskId] = useState<string | null>(null)
  const [taskStatus, setTaskStatus] = useState<ResearchTask | null>(null)
  const [reportMarkdown, setReportMarkdown] = useState<string | null>(null)

  // History state
  const [history, setHistory] = useState<ReportItem[]>([])
  const [selectedHistoryTask, setSelectedHistoryTask] = useState<string | null>(null)
  const [historyReport, setHistoryReport] = useState<string | null>(null)

  const wsRef = useRef<WebSocket | null>(null)

  // WebSocket listener
  const connectWs = useCallback((id: string) => {
    if (wsRef.current) wsRef.current.close()
    const ws = new WebSocket(`${WS_BASE}/ws/research/${id}`)
    wsRef.current = ws

    ws.onmessage = (event) => {
      if (event.data === 'pong') return
      const msg = JSON.parse(event.data)
      
      // Handle streaming chunks specifically
      if (msg.type === 'stream') {
        if (msg.chunk) {
          setReportMarkdown(prev => (prev || '') + msg.chunk)
        }
        return // Do not update general taskStatus below for every stream token
      }

      // Handle standard status updates
      setTaskStatus(prev => prev ? {
        ...prev,
        status: msg.status,
        progress: msg.progress,
        current_agent: msg.current_agent,
      } : null)

      if (msg.type === 'completed') {
        addToast('🎉 리서치가 완료되었습니다!', 'success')
        // We might not need to fetch the full report if it was fully streamed, 
        // but fetching it again ensures we have the final formatted version + references.
        fetchReport(id)
        ws.close()
      }
      if (msg.type === 'error') {
        addToast('리서치 중 오류가 발생했습니다.', 'error')
        ws.close()
      }
    }

    // Ping to keep alive
    const ping = setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) ws.send('ping')
    }, 20000)
    ws.onclose = () => clearInterval(ping)
  }, [addToast])

  const fetchReport = async (id: string) => {
    const res = await fetch(`${API_BASE}/api/reports/${id}/markdown`)
    if (res.ok) {
      const data = await res.json()
      setReportMarkdown(data.markdown)
    }
  }

  // Poll status as fallback
  useEffect(() => {
    if (!taskId || taskStatus?.status === 'completed' || taskStatus?.status === 'failed') return
    const interval = setInterval(async () => {
      const res = await fetch(`${API_BASE}/api/research/${taskId}`)
      if (res.ok) {
        const data: ResearchTask = await res.json()
        if (data.status === 'completed' || data.status === 'failed') {
          setTaskStatus(data)
          if (data.status === 'completed' && !reportMarkdown) {
            fetchReport(taskId)
            clearInterval(interval)
          }
        }
      }
    }, 3000)
    return () => clearInterval(interval)
  }, [taskId, taskStatus?.status, reportMarkdown])

  const handleSubmit = async () => {
    if (!topic.trim()) return
    setLoading(true)
    setReportMarkdown(null)
    setTaskId(null)
    setTaskStatus(null)

    try {
      const formData = new FormData()
      formData.append('topic', topic.trim())
      formData.append('language', language)
      formData.append('custom_text', customText.trim())
      files.forEach(f => formData.append('files', f))

      const res = await fetch(`${API_BASE}/api/research`, {
        method: 'POST',
        body: formData,
      })
      const data = await res.json()
      setTaskId(data.task_id)
      setTaskStatus({
        task_id: data.task_id,
        topic: topic.trim(),
        status: 'pending',
        progress: 0,
        current_agent: 'planner',
        created_at: new Date().toISOString(),
      })
      connectWs(data.task_id)
      addToast('🚀 리서치를 시작했습니다!', 'info')
    } catch {
      addToast('서버에 연결할 수 없습니다.', 'error')
    } finally {
      setLoading(false)
    }
  }

  const fetchHistory = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/reports`)
      if (res.ok) setHistory(await res.json())
    } catch { /* ignore */ }
  }

  const loadHistoryReport = async (id: string) => {
    setSelectedHistoryTask(id)
    setHistoryReport(null)
    const res = await fetch(`${API_BASE}/api/reports/${id}/markdown`)
    if (res.ok) {
      const data = await res.json()
      setHistoryReport(data.markdown)
    }
  }

  const downloadPdf = (id: string) => {
    window.open(`${API_BASE}/api/reports/${id}/pdf`, '_blank')
  }

  useEffect(() => {
    if (page === 'history') fetchHistory()
  }, [page])

  // ─── Render ──────────────────────────────────────────────────────────────────

  const isRunning = taskStatus && !['completed', 'failed'].includes(taskStatus.status)
  const doneIndex = agentDoneIndex(taskStatus?.current_agent)

  return (
    <div className="app">
      {/* Header */}
      <header className="header">
        <div className="container">
          <div className="header-inner">
            <div className="logo">
              <div className="logo-icon">🤖</div>
              <span className="logo-text">Multi-Agent Research</span>
            </div>
            <nav className="nav">
              <button
                id="btn-research-tab"
                className={`nav-btn ${page === 'research' ? 'active' : ''}`}
                onClick={() => setPage('research')}
              >🔬 리서치</button>
              <button
                id="btn-history-tab"
                className={`nav-btn ${page === 'history' ? 'active' : ''}`}
                onClick={() => setPage('history')}
              >📚 이력</button>
            </nav>
          </div>
        </div>
      </header>

      {/* Main */}
      <main className="main">
        <div className="container">

          {page === 'research' && (
            <>
              {/* Hero */}
              <div className="hero">
                <div className="hero-badge">
                  <span>✨</span> AI Agent 협업 리서치 시스템
                </div>
                <h1 className="hero-title">
                  주제만 입력하면<br />
                  <span className="gradient-text">깊이 있는 리포트</span> 자동 완성
                </h1>
                <p className="hero-desc">
                  Planner · Search · Summary · Verification · Report Writer<br />
                  5개의 AI Agent가 협업하여 신뢰할 수 있는 리서치를 수행합니다.
                </p>
              </div>

              {/* Form */}
              <div className="form-card">
                <label className="form-label" htmlFor="topic-input">리서치 주제</label>
                <textarea
                  id="topic-input"
                  className="form-textarea"
                  placeholder="예: 2024년 AI 반도체 시장 동향과 주요 기업 분석"
                  value={topic}
                  onChange={e => setTopic(e.target.value)}
                  rows={4}
                  disabled={!!isRunning}
                />

                <div className="form-options">
                  <span style={{ fontSize: 13, color: 'var(--text-muted)', alignSelf: 'center' }}>언어:</span>
                  {[{ value: 'ko', label: '🇰🇷 한국어' }, { value: 'en', label: '🇺🇸 English' }].map(opt => (
                    <button
                      key={opt.value}
                      id={`lang-${opt.value}`}
                      className={`option-chip ${language === opt.value ? 'selected' : ''}`}
                      onClick={() => setLanguage(opt.value)}
                      disabled={!!isRunning}
                    >{opt.label}</button>
                  ))}
                </div>

                <label className="form-label" htmlFor="custom-text">참고 자료 및 지시사항 (선택)</label>
                <textarea
                  id="custom-text"
                  className="form-textarea"
                  placeholder="AI가 우선적으로 참고할 텍스트나 가이드라인을 입력하세요."
                  value={customText}
                  onChange={e => setCustomText(e.target.value)}
                  rows={3}
                  disabled={!!isRunning}
                  style={{ marginBottom: '16px' }}
                />

                <label className="form-label" htmlFor="file-upload">참고 파일 첨부 (선택, PDF/TXT/CSV)</label>
                <div style={{ marginBottom: '24px' }}>
                  <input
                    type="file"
                    id="file-upload"
                    multiple
                    accept=".pdf,.txt,.md,.csv"
                    onChange={e => {
                      if (e.target.files) {
                        setFiles(Array.from(e.target.files))
                      }
                    }}
                    disabled={!!isRunning}
                    style={{ padding: '8px', border: '1px dashed #d1d5db', borderRadius: '6px', width: '100%', background: '#f9fafb' }}
                  />
                  {files.length > 0 && <div style={{ fontSize: '13px', color: 'var(--text-muted)', marginTop: '8px' }}>{files.length}개의 파일 선택됨</div>}
                </div>

                <button
                  id="btn-start-research"
                  className="submit-btn"
                  onClick={handleSubmit}
                  disabled={loading || !!isRunning || !topic.trim()}
                >
                  {loading || isRunning ? (
                    <><span className="spin">⚙</span> 리서치 진행 중...</>
                  ) : (
                    <><span>🚀</span> 리서치 시작</>
                  )}
                </button>
              </div>

              {/* Agent Progress */}
              {taskStatus && (
                <div className="agent-progress-section">
                  <div className="section-title">
                    <span>⚡</span>
                    Agent 진행 상황
                    <span style={{ fontSize: 13, color: 'var(--text-muted)', fontWeight: 400 }}>
                      {taskStatus.topic}
                    </span>
                  </div>

                  <div className="agents-grid">
                    {AGENTS.map((agent, i) => {
                      const isDone = taskStatus.status === 'completed'
                        ? true
                        : i < doneIndex
                      const isActive = taskStatus.current_agent === agent.id && isRunning

                      return (
                        <div
                          key={agent.id}
                          className={`agent-card ${isActive ? 'active' : ''} ${isDone ? 'done' : ''}`}
                        >
                          <span className="agent-icon">{agent.icon}</span>
                          <div className="agent-name">{agent.name}</div>
                          <div className="agent-status-text">
                            {isActive ? '작업 중...' : isDone ? '완료' : agent.desc}
                          </div>
                        </div>
                      )
                    })}
                  </div>

                  <div className="progress-bar-wrap">
                    <div className="progress-header">
                      <span className="progress-label">
                        {taskStatus.status === 'completed' ? '✅ 리서치 완료!' : taskStatus.status === 'failed' ? '❌ 오류 발생' : '🔄 진행 중...'}
                      </span>
                      <span className="progress-pct">{taskStatus.progress}%</span>
                    </div>
                    <div className="progress-track">
                      <div
                        className="progress-fill"
                        style={{ width: `${taskStatus.progress}%` }}
                      />
                    </div>
                  </div>
                </div>
              )}

              {/* Report Output */}
              {reportMarkdown && (
                <div style={{ marginTop: 48 }}>
                  <div className="section-title"><span>📋</span> 생성된 리포트</div>
                  <ReportCard
                    markdown={reportMarkdown}
                    taskId={taskId!}
                    onDownload={() => downloadPdf(taskId!)}
                  />
                </div>
              )}
            </>
          )}

          {page === 'history' && (
            <>
              <div className="section-title" style={{ marginBottom: 32 }}>
                <span>📚</span> 리서치 이력
              </div>

              {selectedHistoryTask && historyReport ? (
                <>
                  <button
                    id="btn-back-history"
                    className="action-btn"
                    onClick={() => { setSelectedHistoryTask(null); setHistoryReport(null) }}
                    style={{ marginBottom: 24 }}
                  >← 목록으로</button>
                  <ReportCard
                    markdown={historyReport}
                    taskId={selectedHistoryTask}
                    onDownload={() => downloadPdf(selectedHistoryTask)}
                  />
                </>
              ) : (
                <div className="history-grid">
                  {history.length === 0 ? (
                    <div className="empty-state">
                      <div className="icon">📭</div>
                      <h3>리서치 이력이 없습니다</h3>
                      <p>첫 번째 리서치를 시작해보세요!</p>
                    </div>
                  ) : (
                    history.map(item => (
                      <div
                        key={item.task_id}
                        className="history-card"
                        onClick={() => loadHistoryReport(item.task_id)}
                        id={`history-${item.task_id}`}
                      >
                        <div>
                          <div className="history-topic">{item.topic}</div>
                          <div className="history-meta">
                            <span>🕐 {new Date(item.created_at).toLocaleString('ko-KR')}</span>
                            {item.has_pdf && <span>📄 PDF 있음</span>}
                          </div>
                        </div>
                        <span className={`status-badge ${item.status}`}>{item.status}</span>
                      </div>
                    ))
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </main>

      {/* Toasts */}
      <div className="toast-container">
        {toasts.map(t => (
          <div key={t.id} className={`toast ${t.type}`}>{t.message}</div>
        ))}
      </div>
    </div>
  )
}

// ─── Report Card Component ────────────────────────────────────────────────────

function ReportCard({
  markdown,
  taskId,
  onDownload,
}: {
  markdown: string
  taskId: string
  onDownload: () => void
}) {
  // Simple MD → HTML (basic, no React-Markdown dep)
  const htmlContent = markdownToHtml(markdown)

  return (
    <div className="report-card">
      <div className="report-header">
        <div className="report-title">📋 리서치 리포트</div>
        <div className="report-actions">
          <button
            id={`btn-download-pdf-${taskId}`}
            className="action-btn primary"
            onClick={onDownload}
          >📥 PDF 다운로드</button>
          <button
            id={`btn-copy-markdown-${taskId}`}
            className="action-btn"
            onClick={() => { navigator.clipboard.writeText(markdown); }}
          >📋 복사</button>
        </div>
      </div>
      <div
        className="report-body"
        dangerouslySetInnerHTML={{ __html: htmlContent }}
      />
    </div>
  )
}

// ─── Minimal Markdown Parser ──────────────────────────────────────────────────

function markdownToHtml(md: string): string {
  return md
    .replace(/^# (.+)$/gm, '<h1>$1</h1>')
    .replace(/^## (.+)$/gm, '<h2>$1</h2>')
    .replace(/^### (.+)$/gm, '<h3>$1</h3>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/`(.+?)`/g, '<code>$1</code>')
    .replace(/^---$/gm, '<hr />')
    .replace(/^\d+\. (.+)$/gm, '<li>$1</li>')
    .replace(/^- (.+)$/gm, '<li>$1</li>')
    .replace(/\[(.+?)\]\((.+?)\)/g, '<a href="$2" target="_blank">$1</a>')
    .replace(/\n\n/g, '</p><p>')
    .replace(/^(?!<[hl]|<li|<hr|<p)(.+)$/gm, '<p>$1</p>')
}
