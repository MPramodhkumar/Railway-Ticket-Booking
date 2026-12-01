import logging
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.dependencies import get_current_user
from app.database.models import User

router = APIRouter(prefix="/api/assistant", tags=["Assistant"])
logger = logging.getLogger(__name__)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    chat_input: str = Field(min_length=1, max_length=1200)
    session_id: str = Field(min_length=1, max_length=128)
    history: list[ChatMessage] = Field(default_factory=list, max_length=8)


def extract_output(value: object) -> str | None:
    if isinstance(value, list):
        for item in reversed(value):
            output = extract_output(item)
            if output:
                return output
    elif isinstance(value, dict):
        for key in ("output", "text", "response", "message"):
            item = value.get(key)
            if isinstance(item, str) and item.strip():
                return item.strip()
        for key in ("json", "data", "result"):
            if key in value:
                output = extract_output(value[key])
                if output:
                    return output
    return None


async def forward_to_n8n(payload: dict) -> httpx.Response:
    async with httpx.AsyncClient(timeout=90) as client:
        return await client.post(settings.N8N_CHAT_WEBHOOK_URL, json=payload)


@router.post("/chat")
async def chat(payload: ChatRequest, _user: User = Depends(get_current_user)):
    if not settings.N8N_CHAT_WEBHOOK_URL:
        raise HTTPException(status_code=503, detail="Railway assistant is not configured")

    try:
        response = await forward_to_n8n({
            "action": "sendMessage",
            "sessionId": payload.session_id,
            "chatInput": payload.chat_input.strip(),
        })
    except httpx.TimeoutException as exc:
        logger.warning("n8n chat request timed out")
        raise HTTPException(status_code=504, detail="The railway assistant took too long to respond") from exc
    except httpx.RequestError as exc:
        logger.exception("Could not reach n8n chat webhook")
        raise HTTPException(status_code=502, detail="The railway assistant is temporarily unavailable") from exc

    if not response.is_success:
        logger.error("n8n chat webhook returned HTTP %s", response.status_code)
        raise HTTPException(status_code=502, detail="The railway assistant could not process this message")

    try:
        result = response.json()
    except ValueError as exc:
        logger.exception("n8n chat webhook returned invalid JSON")
        raise HTTPException(status_code=502, detail="The railway assistant returned an invalid response") from exc

    output = extract_output(result)
    if not output:
        logger.error("n8n chat webhook response contained no assistant output")
        raise HTTPException(status_code=502, detail="The railway assistant returned an empty response")
    return {"output": output}
