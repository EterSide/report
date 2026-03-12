"""
WebSocket 매니저 — 리서치 진행 상황을 실시간으로 클라이언트에 전달합니다.
"""
import json
from typing import Any
from fastapi import WebSocket, WebSocketDisconnect


class ConnectionManager:
    """WebSocket 연결 관리"""

    def __init__(self):
        # task_id → 연결된 WebSocket 목록
        self._connections: dict[str, list[WebSocket]] = {}

    async def connect(self, task_id: str, websocket: WebSocket):
        await websocket.accept()
        if task_id not in self._connections:
            self._connections[task_id] = []
        self._connections[task_id].append(websocket)

    def disconnect(self, task_id: str, websocket: WebSocket):
        if task_id in self._connections:
            self._connections[task_id].discard(websocket) if hasattr(
                self._connections[task_id], "discard"
            ) else None
            try:
                self._connections[task_id].remove(websocket)
            except ValueError:
                pass

    async def broadcast(self, task_id: str, message: dict[str, Any]):
        """특정 task_id를 구독 중인 모든 클라이언트에 메시지 전송"""
        if task_id not in self._connections:
            return

        dead_connections = []
        for ws in self._connections[task_id]:
            try:
                await ws.send_text(json.dumps(message, ensure_ascii=False))
            except Exception:
                dead_connections.append(ws)

        for ws in dead_connections:
            self.disconnect(task_id, ws)


manager = ConnectionManager()


async def notify_progress(task_id: str, message: dict[str, Any]):
    """외부에서 진행 상황을 알릴 때 사용"""
    await manager.broadcast(task_id, message)


def get_websocket_router():
    from fastapi import APIRouter
    ws_router = APIRouter()

    @ws_router.websocket("/ws/research/{task_id}")
    async def websocket_endpoint(task_id: str, websocket: WebSocket):
        await manager.connect(task_id, websocket)
        try:
            # 연결 유지 (ping/pong)
            while True:
                data = await websocket.receive_text()
                if data == "ping":
                    await websocket.send_text("pong")
        except WebSocketDisconnect:
            manager.disconnect(task_id, websocket)

    return ws_router
