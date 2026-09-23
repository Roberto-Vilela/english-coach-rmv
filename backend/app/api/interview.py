from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile

from app.data.interview_personas import get_persona, persona_job_text
from app.models.interview import (
    InterviewReport,
    InterviewPrepareResponse,
    InterviewRespondRequest,
    InterviewStartRequest,
)
from app.services.interview_coach import (
    end_session,
    get_report,
    get_session,
    respond,
    start_session,
)
from app.services.interview_input import build_interview_context, prepare_interview_input

router = APIRouter(prefix="/api/interview", tags=["interview"])


@router.post("/prepare", response_model=InterviewPrepareResponse)
async def prepare(
    job_source: str = Form("text"),
    persona_id: str | None = Form(None),
    job_url: str | None = Form(None),
    job_text: str | None = Form(None),
    job_pdf: UploadFile | None = File(None),
    resume_pdf: UploadFile | None = File(None),
):
    if not resume_pdf:
        raise HTTPException(status_code=400, detail="Upload your resume PDF.")
    try:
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
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Could not prepare the interview inputs.") from exc


@router.post("/start")
async def start(req: InterviewStartRequest, request: Request):
    try:
        job_rules = req.job_rules
        structured_context = req.structured_context
        if req.persona_id:
            persona = get_persona(req.persona_id)
            job_rules = persona_job_text(persona)
            structured_context = build_interview_context(persona["job_title"], job_rules, req.user_profile)
        session = await start_session(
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
        )
        last_turn = session.turns[-1] if session.turns else None
        return {
            "session_id": session.session_id,
            "response": last_turn.content if last_turn else "",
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
    }


@router.get("/{session_id}/report")
async def report(session_id: str):
    try:
        report_data: InterviewReport = await get_report(session_id)
        return report_data.model_dump()
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
