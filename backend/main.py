"""
A1 Telekom Voice-Bot – FastAPI backend.

Endpoints:
  GET  /               → serve frontend
  POST /api/session    → create a new session, returns {session_id, greeting}
  WS   /ws/{session_id} → real-time bidirectional chat via WebSocket
  GET  /api/session/{session_id}/state → current session state (debug)
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from bot import GREETING, process_message
from session_manager import SessionManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="A1 Telekom Voice Bot")
session_manager = SessionManager()

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

# ─────────────────────────────────────────────────────────────────────────────
# REST endpoints
# ─────────────────────────────────────────────────────────────────────────────


@app.post("/api/session")
async def create_session():
    """Create a new conversation session."""
    session = session_manager.create_session()
    logger.info("New session: %s", session.session_id)
    return {"session_id": session.session_id, "greeting": GREETING}


@app.get("/api/session/{session_id}/state")
async def get_session_state(session_id: str):
    """Return collected session data (useful for debugging)."""
    session = session_manager.get(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "session_id": session.session_id,
        "customer_type": session.customer_type,
        "msisdn": session.msisdn,
        "age": session.age,
        "household_persons": session.household_persons,
        "household_address": session.household_address,
        "available_speed_mbit": session.available_speed_mbit,
        "recommended_product": session.recommended_product,
    }


# ─────────────────────────────────────────────────────────────────────────────
# WebSocket endpoint
# ─────────────────────────────────────────────────────────────────────────────


@app.websocket("/ws/{session_id}")
async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """Real-time chat channel for a given session."""
    await websocket.accept()

    session = session_manager.get(session_id)
    if not session:
        await websocket.send_json({"type": "error", "text": "Session not found."})
        await websocket.close()
        return

    logger.info("WS connected: session=%s", session_id)

    try:
        while True:
            data = await websocket.receive_json()

            if data.get("type") != "user_message":
                continue

            user_text: str = (data.get("text") or "").strip()
            if not user_text:
                continue

            logger.info("[%s] User: %s", session_id, user_text)

            # Notify frontend that we're processing
            await websocket.send_json({"type": "thinking"})

            try:
                bot_reply = await process_message(session, user_text)
            except Exception as exc:
                logger.exception("Error processing message: %s", exc)
                bot_reply = (
                    "Es tut mir leid, es ist ein technischer Fehler aufgetreten. "
                    "Bitte versuchen Sie es erneut."
                )

            logger.info("[%s] Bot: %s", session_id, bot_reply)
            await websocket.send_json({"type": "bot_message", "text": bot_reply})

    except WebSocketDisconnect:
        logger.info("WS disconnected: session=%s", session_id)


# ─────────────────────────────────────────────────────────────────────────────
# Static frontend
# ─────────────────────────────────────────────────────────────────────────────

if FRONTEND_DIR.exists():
    # Serve static assets (JS, CSS, images …)
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    async def index():
        return FileResponse(str(FRONTEND_DIR / "index.html"))

    @app.get("/{full_path:path}")
    async def catch_all(full_path: str):
        file = FRONTEND_DIR / full_path
        if file.exists() and file.is_file():
            return FileResponse(str(file))
        return FileResponse(str(FRONTEND_DIR / "index.html"))
