from app.services.writing_coach import build_coach_prompt, parse_response


def test_build_coach_prompt():
    prompt = build_coach_prompt("I goes to school.")
    assert "I goes to school." in prompt
    assert "corrected_text" in prompt


def test_parse_response():
    result = parse_response("Some LLM output")
    assert "corrected_text" in result
    assert "feedback_points" in result
