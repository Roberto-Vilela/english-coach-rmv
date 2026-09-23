import os
import re

from app.models.session import WritingSession, WritingTemplate
from app.services.llm_client import call_llm_sync as call_llm
from app.services.utils import parse_json_from_llm

PROJECT_ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
PROMPT_DIR = os.path.join(PROJECT_ROOT, "prompts", "writing_coach")

TEMPLATES: list[WritingTemplate] = [
    WritingTemplate(
        id="base",
        label="General",
        description="General grammar and style correction",
        icon="text_fields",
    ),
    WritingTemplate(
        id="self_intro",
        label="Self Introduction",
        description="Polish your professional self-introduction",
        icon="person",
    ),
    WritingTemplate(
        id="project_defense",
        label="Project Defense",
        description="Strengthen project descriptions and presentations",
        icon="construction",
    ),
    WritingTemplate(
        id="linkedin_about",
        label="LinkedIn About",
        description="Optimize your LinkedIn profile summary",
        icon="badge",
    ),
    WritingTemplate(
        id="cold_email",
        label="Cold Email",
        description="Write persuasive professional emails",
        icon="mail",
    ),
]

_PROMPT_FILE_MAP: dict[str, str] = {
    "base": "base_prompt_en.txt",
    "self_intro": "self_intro_prompt_en.txt",
    "project_defense": "project_defense_prompt_en.txt",
    "linkedin_about": "linkedin_about_prompt_en.txt",
    "cold_email": "cold_email_prompt_en.txt",
}

_BUILTIN_PROMPTS: dict[str, str] = {
    "base": (
        "You are an English writing coach. Analyze the user's text and return ONLY JSON. "
        'Format: {"corrected_text": "...", "improved_text": "...", "corrections": [{"type": "grammar", '
        '"original": "...", "corrected": "...", "explanation": "...", "severity": "medium"}], '
        '"overall_score": 75, "summary": "..."} '
        "Use AMERICAN ENGLISH for all corrections (spelling, grammar, word choice): "
        'e.g. "color" not "colour", "organize" not "organise", "center" not "centre", '
        '"-ize/-ization" endings. Explanations IN BRAZILIAN PORTUGUESE. User text:\n{{TEXT}}'
    ),
}


def _load_prompt(text: str, prompt_type: str) -> str:
    filename = _PROMPT_FILE_MAP.get(prompt_type)
    if filename:
        path = os.path.join(PROMPT_DIR, filename)
        if os.path.exists(path):
            with open(path) as f:
                template = f.read()
            return template.replace("{{TEXT}}", text)
    template = _BUILTIN_PROMPTS.get(prompt_type, _BUILTIN_PROMPTS["base"])
    return template.replace("{{TEXT}}", text)


def _extract_section(section: str, label: str) -> str:
    val = re.sub(rf"^.*?{label}[^:]*:", "", section, flags=re.I).strip().strip('"').strip("'")
    return val if val else ""


def _section_result(s: str) -> dict | None:
    lower = s.lower()
    if "corrected" in lower and "improved" not in lower:
        val = _extract_section(s, "corrected")
        return {"corrected_text": val} if val else None
    if "improved" in lower:
        val = _extract_section(s, "improved")
        return {"improved_text": val} if val else None
    if "feedback" in lower or "correction" in lower:
        items = re.findall(r"[-*]\s*(.*)", s)
        if items:
            return {
                "corrections": [
                    {"type": "grammar", "original": "", "corrected": "", "explanation": i.strip(), "severity": "medium"}
                    for i in items
                    if i.strip()
                ]
            }
    if "score" in lower:
        nums = re.findall(r"\d+", s)
        if nums:
            return {"overall_score": min(int(nums[0]), 100)}
    if "summary" in lower:
        val = _extract_section(s, "summary")
        return {"summary": val} if val else None
    return None


def _fallback_parse(raw: str) -> dict:
    result: dict = {
        "corrected_text": "",
        "improved_text": "",
        "corrections": [],
        "overall_score": 50,
        "summary": "Review completed.",
    }
    sections = re.split(r"\n\s*(?=\d\.\s*(?:corrected|improved|feedback|summary|score))", raw, flags=re.IGNORECASE)
    for section in sections:
        update = _section_result(section.strip())
        if update:
            result.update(update)
    return result


_REPAIR_PROMPT = (
    "Sua resposta anterior nao era um JSON valido. Responda APENAS com JSON valido, "
    "usando exatamente o schema descrito na instrucao original, sem texto fora do JSON.\n\n"
)


def _coerce_score(value) -> int:
    if value is None:
        return 50
    try:
        return max(0, min(100, int(float(str(value)))))
    except (TypeError, ValueError):
        return 50


def _normalize_analysis(raw: dict) -> dict:
    raw.setdefault("corrected_text", "")
    raw.setdefault("improved_text", "")
    raw["overall_score"] = _coerce_score(raw.get("overall_score"))
    raw.setdefault("summary", "Review completed.")
    corrections = raw.get("corrections", [])
    if not isinstance(corrections, list):
        corrections = []
    clean = [c for c in corrections if isinstance(c, dict)]
    for c in clean:
        c.setdefault("type", "grammar")
        c.setdefault("severity", "medium")
        c.setdefault("explanation", "")
        c.setdefault("original", "")
        c.setdefault("corrected", "")
    raw["corrections"] = clean
    return raw


def analyze_text(session: WritingSession) -> dict:
    prompt = _load_prompt(session.text, session.prompt_type)
    for attempt in range(2):
        llm_response = call_llm(prompt, max_tokens=1200)
        parsed = parse_json_from_llm(llm_response)
        if parsed is not None:
            return _normalize_analysis(parsed)
        if attempt == 0:
            fallback = _normalize_analysis(_fallback_parse(llm_response))
            if fallback["corrections"] or fallback["summary"] != "Review completed." or fallback["overall_score"] != 50:
                return fallback
            prompt = _REPAIR_PROMPT + prompt
        else:
            break
    return _normalize_analysis(
        {
            "corrected_text": "",
            "improved_text": "",
            "corrections": [],
            "overall_score": 0,
            "summary": "Nao foi possivel gerar a analise completa. Tente novamente.",
        }
    )


def list_templates() -> list[WritingTemplate]:
    return TEMPLATES
