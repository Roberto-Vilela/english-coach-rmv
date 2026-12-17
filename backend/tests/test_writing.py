import pytest
from unittest.mock import patch

from app.models.session import WritingSession
from app.services.writing_coach import _load_prompt, analyze_text, list_templates

VALID_JSON = """{
  "corrected_text": "I go to school.",
  "improved_text": "I am a student at a local school.",
  "corrections": [
    {"type": "grammar", "original": "I goes", "corrected": "I go",
     "explanation": "Verbo na 3a pessoa", "severity": "high"}
  ],
  "overall_score": 82,
  "summary": "Bom texto."
}"""


def test_list_templates_returns_five_presets():
    templates = list_templates()
    assert [t.id for t in templates] == [
        "base",
        "self_intro",
        "project_defense",
        "linkedin_about",
        "cold_email",
    ]


def test_load_prompt_replaces_text():
    prompt = _load_prompt("I goes to school.", "base")
    assert "I goes to school." in prompt


def test_load_prompt_falls_back_for_unknown_type():
    prompt = _load_prompt("Hi", "unknown_type")
    assert "Hi" in prompt


def test_analyze_text_returns_normalized_json():
    session = WritingSession(text="I goes to school.", prompt_type="base")
    with patch("app.services.writing_coach.call_llm", return_value=VALID_JSON) as mock:
        result = analyze_text(session)
    mock.assert_called_once()
    assert result["corrected_text"] == "I go to school."
    assert result["overall_score"] == 82
    assert len(result["corrections"]) == 1


def test_analyze_text_repairs_non_json_with_second_call():
    session = WritingSession(text="Hello", prompt_type="base")
    with patch("app.services.writing_coach.call_llm", side_effect=["not json at all", VALID_JSON]) as mock:
        result = analyze_text(session)
    assert mock.call_count == 2
    assert result["corrected_text"] == "I go to school."


def test_analyze_text_reports_failure_instead_of_inventing_zero_score():
    session = WritingSession(text="Hello", prompt_type="base")
    with patch("app.services.writing_coach.call_llm", return_value="still not json") as mock:
        with pytest.raises(ValueError, match="usable writing analysis"):
            analyze_text(session)
    assert mock.call_count == 2


def test_partial_json_is_not_presented_as_a_scored_analysis():
    session = WritingSession(text="Hello", prompt_type="base")
    with patch("app.services.writing_coach.call_llm", return_value='{"summary":"OK"}'):
        with pytest.raises(ValueError, match="usable writing analysis"):
            analyze_text(session)
