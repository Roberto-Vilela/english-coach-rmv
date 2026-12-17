import re
import sqlite3

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile

from ..data.interview_personas import get_persona, persona_job_text
from ..models.interview import (
    InterviewReport,
    InterviewPrepareResponse,
    InterviewRespondRequest,
    InterviewStartRequest,
)
from ..services.interview_coach import (
    end_session,
    get_report,
    get_session,
    respond,
    start_session,
)
from ..services.llm_client import LLMUnavailableError
from ..services.interview_input import build_interview_context, prepare_interview_input

from ..models.candidate_memory import CandidateMemory, MemoryDraftRequest
from ..services.candidate_memory import build_candidate_memory, memory_store


router = APIRouter(prefix="/api/interview", tags=["interview"])


def learner_key(x_learner_key: str = Header(...)) -> str:
    # A random browser-held capability, not the guessable legacy user_id.
    if not re.fullmatch(r"[a-f0-9]{64}", x_learner_key):
        raise HTTPException(status_code=400, detail="Invalid learner key.")
    return x_learner_key


@router.post("/memory/draft", response_model=CandidateMemory)
async def memory_draft(req: MemoryDraftRequest, key: str = Depends(learner_key)):
    return build_candidate_memory(req.resume_text)


@router.get("/memory/profile", response_model=CandidateMemory)
async def read_memory(key: str = Depends(learner_key)):
    try:
        return memory_store.load(key)
    except (sqlite3.Error, ValueError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Profile storage is unavailable. Try again before editing.") from exc


@router.put("/memory/profile", response_model=CandidateMemory)
async def save_memory(req: CandidateMemory, key: str = Depends(learner_key)):
    # PUT is explicit human review. No model output is written automatically.
    try:
        memory_store.save(key, req)
    except (sqlite3.Error, OSError) as exc:
        raise HTTPException(status_code=503, detail="Profile was not saved. Check storage and retry.") from exc
    return req


@router.delete("/memory/profile")
async def delete_memory(key: str = Depends(learner_key)):
    try:
        memory_store.delete(key)
    except (sqlite3.Error, OSError) as exc:
        raise HTTPException(status_code=503, detail="Profile was not deleted. Check storage and retry.") from exc
    return {"deleted": True}


@router.post("/prepare", response_model=InterviewPrepareResponse)
async def prepare(
    job_source: str = Form("text"),
    persona_id: str | None = Form(None),
    job_url: str | None = Form(None),
    job_text: str | None = Form(None),
    job_pdf: UploadFile | None = File(None),
    resume_pdf: UploadFile | None = File(None),
):
    try:
        if not resume_pdf:
            raise HTTPException(status_code=400, detail="Upload your resume PDF.")
        job_title, job_description, resume_text, warnings = await prepare_interview_input(
            job_source=job_source,
            persona_id=persona_id,
            job_url=job_url,
            job_text=job_text,
            job_pdf=await job_pdf.read() if job_pdf else None,
            resume_pdf=await resume_pdf.read(),
        )
        return InterviewPrepareResponse(
            job_title=job_title,
            job_description=job_description,
            resume_text=resume_text,
            warnings=warnings,
            context=build_interview_context(job_title, job_description, resume_text),
            persona_id=persona_id,
        )
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Could not prepare the interview inputs.") from exc

    finally:
        # Release spooled temporary files immediately, including on parsing failure.
        try:
            if resume_pdf is not None:
                await resume_pdf.close()
        finally:
            if job_pdf is not None:
                await job_pdf.close()


@router.post("/start")
async def start(req: InterviewStartRequest, request: Request):
    try:
        from .llm_config import llm_readiness

        readiness = await llm_readiness()
        if not readiness.get("ready"):
            raise HTTPException(status_code=503, detail=readiness.get("hint", "Select and validate a chat model in Settings."))
        job_rules = req.job_rules
        structured_context = req.structured_context
        if req.persona_id:
            persona = get_persona(req.persona_id)
            job_rules = persona_job_text(persona)
            structured_context = build_interview_context(persona["job_title"], job_rules, req.user_profile)
        session = await start_session(
            memory_owner_hash=memory_store.owner_hash(learner_key(request.headers["x-learner-key"])) if request.headers.get("x-learner-key") else None,
            user_profile=req.user_profile,
            job_rules=job_rules,
            structured_context=structured_context,
            persona_id=req.persona_id,
            user_id=req.user_id,
            generate_opening=False,
            practice_question=req.practice_question,
            custom_questions=req.custom_questions,
            turn_mode=req.turn_mode,
            max_questions=req.max_questions,
        )
        ws_url = f"/api/interview/voice/ws?session_id={session.session_id}"
        return {
            "session_id": session.session_id,
            "question": "",
            "status": session.status,
            "phase": session.interview_phase,
            "focus": session.current_focus,
            "max_questions": session.max_questions,
            "ws_url": ws_url,
        }
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/respond")
async def respond_endpoint(req: InterviewRespondRequest):
    try:
        session = await respond(
            session_id=req.session_id,
            user_message=req.user_message,
            turn_id=req.turn_id,
        )
        return {
            "session_id": session.session_id,
            "response": session.last_response_text if not session.response_error else "",
            "response_error": session.response_error,
            "pending_response_id": session.pending_response_id,
            "status": session.status,
            "phase": session.interview_phase,
            "focus": session.current_focus,
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{session_id}/end")
async def end(session_id: str):
    try:
        session = end_session(session_id)
        return {
            "session_id": session.session_id,
            "status": session.status,
            "total_turns": len(session.turns),
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{session_id}")
async def history(session_id: str):
    session = get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "session_id": session.session_id,
        "status": session.status,
        "phase": session.interview_phase,
        "focus": session.current_focus,
        "turns": [t.model_dump() for t in session.turns],
        "response_error": session.response_error,
        "pending_response_id": session.pending_response_id,
        "completion_reason": session.completion_reason,
        "resume_discarded_at": session.resume_discarded_at,
        "coach_revision": session.coach_revision,
    }


@router.get("/{session_id}/report")
async def report(session_id: str):
    try:
        report_data: InterviewReport = await get_report(session_id)
        return report_data.model_dump()
    except LLMUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
