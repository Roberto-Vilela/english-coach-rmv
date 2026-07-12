from fastapi import FastAPI
from app.api.interview import router as interview_router
from app.api.voice_interview import router as voice_interview_router
from app.api.writing import router as writing_router

app = FastAPI(title="English Coach - RMV", version="0.1.0")

app.include_router(interview_router)
app.include_router(voice_interview_router)
app.include_router(writing_router)


@app.get("/")
async def root():
    return {"message": "English Coach - RMV API"}
