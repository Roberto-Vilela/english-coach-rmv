import asyncio
import logging
import os
import signal
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.interview import router as interview_router
from app.api.llm_config import router as llm_config_router
from app.api.logs import router as logs_router
from app.api.openai_voice import router as openai_voice_router
from app.api.voice_interview import router as voice_interview_router
from app.api.writing import router as writing_router
from app.core.auth import require_admin
from .core.build_info import build_status
from app.core.logging_config import setup_logging
from app.voice.models import preload_voice_models

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logging.getLogger(__name__).info("Coach runtime %s", build_status())
    # Warm Whisper/Kokoro model caches on a worker thread so the first
    # interview connection never blocks the event loop on a model load.
    preload_task = asyncio.create_task(preload_voice_models())
    yield
    preload_task.cancel()


app = FastAPI(title="English Coach - RMV", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5174", "http://127.0.0.1:5174"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(interview_router)
app.include_router(voice_interview_router)
app.include_router(writing_router)
app.include_router(llm_config_router)
app.include_router(openai_voice_router)
app.include_router(logs_router)


@app.get("/")
async def root():
    return {"message": "English Coach - RMV API"}


@app.get("/api/health")
async def health():
    return {"status": "ok", **build_status()}


@app.post("/api/shutdown", dependencies=[Depends(require_admin)])
async def shutdown():
    async def _delayed_kill():
        await asyncio.sleep(0.1)
        os.kill(os.getpid(), signal.SIGTERM)
    asyncio.create_task(_delayed_kill())
    return Response(status_code=200)
