"""Normalize job and resume sources before an interview starts."""

import ipaddress
import re
import socket
from html.parser import HTMLParser
from io import BytesIO
from urllib.parse import urlparse

import httpx
from pypdf import PdfReader

from app.data.interview_personas import get_persona, persona_job_text
from app.models.interview import CandidateContext, InterviewContext, JobContext

MAX_PDF_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 30
MAX_TEXT_LENGTH = 12000
MAX_URL_BYTES = 5 * 1024 * 1024
_SKILL_TERMS = (
    "python", "javascript", "typescript", "react", "java", "sql", "azure", "aws", "docker",
    "kubernetes", "api", "rest", "graphql", "llm", "ai", "machine learning", "automation",
    "workflow", "postgresql", "git", "fastapi", "node.js", "testing", "analytics", "n8n",
    "webhooks", "hubspot", "sop", "human-in-the-loop", "low-code", "no-code",
)


def _clean_items(lines: list[str], limit: int = 8) -> list[str]:
    items: list[str] = []
    for line in lines:
        cleaned = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip()
        if len(cleaned) < 8 or cleaned.lower() in {item.lower() for item in items}:
            continue
        items.append(cleaned)
        if len(items) >= limit:
            break
    return items


def _section_lines(text: str, headings: tuple[str, ...]) -> list[str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    active = False
    result: list[str] = []
    for line in lines:
        normalized = re.sub(r"[^a-z ]", "", line.lower()).strip()
        if any(heading in normalized for heading in headings):
            active = True
            continue
        if active and re.match(r"^[A-Z][A-Za-z /&-]{2,40}:?$", line) and not line.startswith(("-", "*")):
            break
        if active:
            result.append(line)
    return _clean_items(result)


def _found_skills(text: str) -> list[str]:
    # Word-boundary matching: short terms like "ai", "rest", or "java" must
    # not match inside other words ("air", "restaurant", "javascript").
    # Multi-word terms allow flexible whitespace between words.
    lowered = text.lower()
    found: list[str] = []
    for term in _SKILL_TERMS:
        pattern = r"\b" + r"\s+".join(re.escape(part) for part in term.split()) + r"\b"
        try:
            matched = re.search(pattern, lowered)
        except re.error:
            matched = None
        if matched:
            found.append(term)
    return found


_CONTACT_LINE_RE = re.compile(
    r"@|https?://|linkedin\.com|\.com\b|\+?\d[\d\s().-]{7,}|"
    r"^\s*(email|phone|tel|address|location)\s*:",
    re.IGNORECASE,
)


def _candidate_headline(resume_text: str) -> str:
    """Pick a summary-like line, never an address/contact/first-arbitrary line."""
    lines = [line.strip() for line in resume_text.splitlines() if line.strip()]
    for line in lines:
        if not 20 <= len(line) <= 160:
            continue
        if _CONTACT_LINE_RE.search(line):
            continue
        if re.match(r"^[A-Z][A-Za-z /&-]{2,40}:?$", line):
            continue
        return line
    for line in lines:
        if 20 <= len(line) <= 160 and "@" not in line:
            return line
    return ""


def build_interview_context(job_title: str, job_description: str, resume_text: str) -> InterviewContext:
    """Create a compact, deterministic context so prompts use signal, not raw document noise."""
    job_text = f"{job_title}\n{job_description}".strip()
    title = job_title.strip()
    if not title:
        title_match = re.search(r"(?:role|position|job title|opening)\s*[:\-]\s*([^\n|]+)", job_description, re.I)
        title = title_match.group(1).strip() if title_match else ""
    company_match = re.search(r"(?:company(?:\s+name)?|employer|organization)\s*[:\-]\s*([^\n|]+)", job_description, re.I)
    seniority_match = re.search(r"\b(entry[- ]level|junior|mid[- ]level|senior|lead|manager|director|principal)\b", job_text, re.I)
    responsibilities = _section_lines(job_description, ("responsibilities", "what you will do", "your role"))
    required = _section_lines(job_description, ("requirements", "required qualifications", "must have", "qualifications"))
    preferred = _section_lines(job_description, ("preferred", "nice to have", "bonus", "desired"))
    if not responsibilities:
        responsibilities = _clean_items([line for line in job_description.splitlines() if re.search(r"\b(build|design|lead|manage|develop|create|support|deliver)\b", line, re.I)])
    job_skills = _found_skills(job_text)
    candidate_skills = _found_skills(resume_text)
    matching = [skill for skill in job_skills if skill in candidate_skills]
    gaps = [skill for skill in job_skills if skill not in candidate_skills]
    focus = ["role alignment", "specific project examples"]
    if responsibilities:
        focus.append("responsibilities and measurable outcomes")
    if gaps:
        focus.append("evidence for key requirements")
    return InterviewContext(
        job=JobContext(
            title=title,
            company=company_match.group(1).strip() if company_match else "",
            seniority=seniority_match.group(1) if seniority_match else "",
            responsibilities=responsibilities,
            required_skills=required or job_skills[:8],
            preferred_skills=preferred,
        ),
        candidate=CandidateContext(
            headline=_candidate_headline(resume_text),
            experience_highlights=_section_lines(resume_text, ("experience", "employment", "projects")),
            skills=candidate_skills,
        ),
        matching_skills=matching,
        possible_gaps=gaps,
        interview_focus=focus,
    )


class _PageTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self._in_title = False
        self._ignored_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "title":
            self._in_title = True
        if tag in {"script", "style", "noscript", "svg"}:
            self._ignored_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        if tag in {"script", "style", "noscript", "svg"} and self._ignored_depth:
            self._ignored_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        cleaned = re.sub(r"\s+", " ", data).strip()
        if not cleaned:
            return
        if self._in_title:
            self.title_parts.append(cleaned)
        else:
            self.text_parts.append(cleaned)


def _limit_text(text: str, label: str) -> tuple[str, list[str]]:
    normalized = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(normalized) <= MAX_TEXT_LENGTH:
        return normalized, []
    return normalized[:MAX_TEXT_LENGTH], [f"{label} was truncated to {MAX_TEXT_LENGTH} characters."]


def extract_pdf_text(content: bytes, label: str) -> tuple[str, list[str]]:
    if len(content) > MAX_PDF_BYTES:
        raise ValueError(f"{label} is too large. The maximum size is 10 MB.")
    if not content.startswith(b"%PDF"):
        raise ValueError(f"{label} must be a valid PDF file.")
    try:
        reader = PdfReader(BytesIO(content))
        if len(reader.pages) > MAX_PDF_PAGES:
            raise ValueError(f"{label} has too many pages. The maximum is {MAX_PDF_PAGES}.")
        text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(f"Could not read {label}.") from exc
    text, warnings = _limit_text(text, label)
    if not text:
        raise ValueError(f"{label} does not contain selectable text.")
    return text, warnings


def _is_public_host(hostname: str) -> bool:
    try:
        addresses = socket.getaddrinfo(hostname, None)
    except socket.gaierror as exc:
        raise ValueError("The job URL host could not be resolved.") from exc
    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False
    return True


async def fetch_job_url(url: str) -> tuple[str, str, list[str]]:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Use a public http:// or https:// job URL without credentials.")
    if not _is_public_host(parsed.hostname):
        raise ValueError("For security, private or local URLs cannot be fetched.")

    try:
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=httpx.Timeout(15.0, connect=5.0),
            headers={"User-Agent": "EnglishCoachRMV/1.0"},
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise ValueError("The job URL could not be downloaded. Try pasting the description or uploading a PDF.") from exc

    if len(response.content) > MAX_URL_BYTES:
        raise ValueError("The job page is too large to process.")
    content_type = response.headers.get("content-type", "").lower()
    if "pdf" in content_type or response.content.startswith(b"%PDF"):
        text, warnings = extract_pdf_text(response.content, "The job PDF")
        return "", text, warnings

    parser = _PageTextParser()
    parser.feed(response.text)
    text, warnings = _limit_text("\n".join(parser.text_parts), "The job page")
    if not text:
        raise ValueError("The job page did not contain readable text. Try pasting the description or uploading a PDF.")
    title = " ".join(parser.title_parts).strip()
    title = re.split(r"\s+[|–—-]\s+", title, maxsplit=1)[0].strip()
    return title, text, warnings


async def prepare_interview_input(
    *,
    job_source: str,
    persona_id: str | None = None,
    job_url: str | None,
    job_text: str | None,
    job_pdf: bytes | None,
    resume_pdf: bytes,
) -> tuple[str, str, str, list[str]]:
    warnings: list[str] = []
    if persona_id:
        persona = get_persona(persona_id)
        job_title = persona["job_title"]
        job_description = persona_job_text(persona)
    elif job_source == "url":
        if not job_url:
            raise ValueError("Enter a job URL.")
        job_title, job_description, source_warnings = await fetch_job_url(job_url)
        warnings.extend(source_warnings)
    elif job_source == "pdf":
        if not job_pdf:
            raise ValueError("Upload the job description PDF.")
        job_description, source_warnings = extract_pdf_text(job_pdf, "The job PDF")
        job_title, warnings = "", source_warnings
    elif job_source == "text":
        if not job_text or not job_text.strip():
            raise ValueError("Paste the full job description.")
        job_description, source_warnings = _limit_text(job_text, "The job description")
        warnings.extend(source_warnings)
        job_title = ""
    else:
        raise ValueError("Choose URL, PDF, or pasted text as the job source.")

    resume_text, resume_warnings = extract_pdf_text(resume_pdf, "The resume PDF")
    warnings.extend(resume_warnings)
    return job_title, job_description, resume_text, warnings
