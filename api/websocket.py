from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect


router = APIRouter(prefix="/ws")


@router.websocket("/progress")
async def progress(ws: WebSocket):
    await ws.accept()
    try:
        # Minimal progress channel; frontend can send pings.
        while True:
            msg = await ws.receive_text()
            await ws.send_text(f"ack:{msg}")
    except WebSocketDisconnect:
        return

