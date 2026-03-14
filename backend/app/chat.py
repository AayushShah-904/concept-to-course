"""
api/chat.py – Chat / conversation router.

This file was imported in main.py but did not exist, which caused an
ImportError on startup.  Add your chat endpoints here.
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api/chat", tags=["chat"])


# ---------------------------------------------------------------------------
# Add your chat endpoints below, for example:
# ---------------------------------------------------------------------------

# @router.post("/")
# async def chat(request: ChatRequest) -> ChatResponse:
#     ...
