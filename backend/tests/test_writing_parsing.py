from unittest.mock import patch

from app.models.session import WritingSession
from app.services.writing_coach import _load_prompt, analyze_text


def test_load_prompt_falls_back_to_builtin_for_unknown_type():
    prompt = _load_prompt("Some text.", "unknown_type_xyz")
    assert "Some text." in prompt
    assert "corrected_text" in prompt


def test_analyze_text_returns_structured_dict_with_mocked_llm():
    session = WritingSession(text="I goes to school.", prompt_type="base")

    with patch(
        "app.services.writing_coach.call_llm",
        return_value='{"corrected_text": "I go to school.", "improved_text": "I go to school daily.", '
        '"corrections": [], "overall_score": 70, "summary": "Ok."}',
    ):
        result = analyze_text(session)

    assert result["overall_score"] == 70
    assert "corrected_text" in result
    assert "improved_text" in result
