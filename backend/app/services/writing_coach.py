from app.models.session import WritingSession
from app.services.llm_client import call_llm


def analyze_text(session: WritingSession) -> dict:
    prompt = build_coach_prompt(session.text, session.prompt_type)
    llm_response = call_llm(prompt)
    return parse_response(llm_response)


def build_coach_prompt(text: str, prompt_type: str = "base") -> str:
    prompt_intro = (
        "You are an English writing coach. "
        "Analyze the following text and return:\n"
        "1. corrected_text: a grammar-fixed version\n"
        "2. improved_text: a more natural/advanced version\n"
        "3. feedback_points: a list of specific suggestions\n\n"
        f"Text:\n{text}"
    )
    return prompt_intro


def parse_response(raw: str) -> dict:
    return {
        "corrected_text": raw,
        "improved_text": raw,
        "feedback_points": ["Grammar review completed."],
    }
