import asyncio
from unittest.mock import Mock, patch

import pytest

from app.services.interview_input import extract_pdf_text, prepare_interview_input


def test_rejects_non_pdf_upload() -> None:
    with pytest.raises(ValueError, match="valid PDF"):
        extract_pdf_text(b"not a pdf", "The resume PDF")


def test_rejects_empty_pasted_job_description() -> None:
    with pytest.raises(ValueError, match="Paste the full job description"):
        # The resume is not reached because the selected job source is invalid.
        asyncio.run(
            prepare_interview_input(
                job_source="text",
                job_url=None,
                job_text="   ",
                job_pdf=None,
                resume_pdf=b"%PDF-1.7",
            )
        )


def test_prepare_combines_pasted_job_and_resume_text() -> None:
    with patch(
        "app.services.interview_input.extract_pdf_text",
        new=Mock(return_value=("Resume content", [])),
    ) as extract_pdf:
        result = asyncio.run(
            prepare_interview_input(
                job_source="text",
                job_url=None,
                job_text="Senior engineer\nBuild reliable systems.",
                job_pdf=None,
                resume_pdf=b"%PDF-1.7 fake content",
            )
        )

    assert result[0] == ""
    assert result[1] == "Senior engineer\nBuild reliable systems."
    assert result[2] == "Resume content"
    extract_pdf.assert_called_once()
