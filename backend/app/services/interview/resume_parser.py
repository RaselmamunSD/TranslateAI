"""PDF, DOCX, and TXT resume parsing service with review-before-save draft output."""

from __future__ import annotations

import io
import json
import re

from app.core.logging import get_logger
from app.schemas.interview import (
    CandidateProfileIn,
    EmploymentItem,
    ProjectItem,
    ResumeParseDraftOut,
)

from .prompts import build_resume_extract_prompt

logger = get_logger("linguabridge.interview.resume")

_KNOWN_SKILLS = [
    "Python",
    "Django",
    "FastAPI",
    "Flask",
    "JavaScript",
    "TypeScript",
    "React",
    "Next.js",
    "Node.js",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "AWS",
    "Azure",
    "GCP",
    "Docker",
    "Kubernetes",
    "Terraform",
    "CI/CD",
    "GitHub Actions",
    "Linux",
    "Nginx",
    "GraphQL",
    "REST API",
    "Celery",
    "DevOps",
    "SQLAlchemy",
    "WebSockets",
]


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    """Extract readable plain text from PDF, DOCX, or TXT resume files."""
    lower = filename.lower()
    if lower.endswith(".txt") or lower.endswith(".md"):
        return content.decode("utf-8", errors="replace").strip()

    if lower.endswith(".docx"):
        from docx import Document

        doc = Document(io.BytesIO(content))
        parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        return "\n".join(parts).strip()

    if lower.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(p.strip() for p in pages if p.strip()).strip()

    raise ValueError("Unsupported resume format. Please upload a PDF, DOCX, or TXT file.")


def heuristic_parse_resume(filename: str, text: str) -> CandidateProfileIn:
    """Deterministic fallback parser so resume review works even without Gemini API key."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    full_name = lines[0][:120] if lines else ""
    title = lines[1][:160] if len(lines) > 1 and "@" not in lines[1] else ""

    years = 0.0
    m = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*years?\s+(?:of\s+)?experience", text, re.IGNORECASE)
    if m:
        try:
            years = min(50.0, float(m.group(1)))
        except ValueError:
            years = 0.0

    low_text = text.lower()
    skills = [s for s in _KNOWN_SKILLS if re.search(rf"\b{re.escape(s.lower())}\b", low_text)]

    github_match = re.search(r"https?://(?:www\.)?github\.com/[\w\-]+", text, re.IGNORECASE)
    linkedin_match = re.search(r"https?://(?:www\.)?linkedin\.com/in/[\w\-]+", text, re.IGNORECASE)

    return CandidateProfileIn(
        full_name=full_name,
        professional_title=title,
        years_experience=years,
        technical_skills=skills,
        github_url=github_match.group(0) if github_match else "",
        linkedin_info=linkedin_match.group(0) if linkedin_match else "",
        resume_filename=filename,
        raw_resume_text=text[:25000],
    )


class ResumeParserService:
    """Extracts resume text and builds an editable profile draft for user review."""

    async def parse(
        self,
        *,
        filename: str,
        content: bytes,
        api_key: str = "",
        text_model: str = "gemini-2.5-flash",
    ) -> ResumeParseDraftOut:
        raw_text = extract_text_from_bytes(filename, content)
        warnings: list[str] = []
        if not raw_text:
            warnings.append(
                "No text could be extracted. Scanned image PDFs may require text input."
            )
            return ResumeParseDraftOut(
                filename=filename,
                extracted_text="",
                suggested_profile=CandidateProfileIn(resume_filename=filename),
                parser_method="heuristic",
                warnings=warnings,
            )

        if api_key:
            try:
                from google import genai
                from google.genai import types

                client = genai.Client(api_key=api_key)
                resp = await client.aio.models.generate_content(
                    model=text_model,
                    contents=build_resume_extract_prompt(raw_text),
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.1,
                    ),
                )
                parsed = json.loads((resp.text or "{}").strip())
                history = [
                    EmploymentItem(**e)
                    for e in parsed.get("employment_history", [])
                    if isinstance(e, dict)
                ]
                projects = [
                    ProjectItem(**p)
                    for p in parsed.get("previous_projects", [])
                    if isinstance(p, dict)
                ]
                draft = CandidateProfileIn(
                    full_name=str(parsed.get("full_name", "")),
                    professional_title=str(parsed.get("professional_title", "")),
                    years_experience=float(parsed.get("years_experience", 0) or 0),
                    technical_skills=[str(x) for x in parsed.get("technical_skills", [])],
                    employment_history=history,
                    previous_projects=projects,
                    certifications=[str(x) for x in parsed.get("certifications", [])],
                    github_url=str(parsed.get("github_url", "")),
                    portfolio_url=str(parsed.get("portfolio_url", "")),
                    career_objectives=str(parsed.get("career_objectives", "")),
                    strengths=str(parsed.get("strengths", "")),
                    resume_filename=filename,
                    raw_resume_text=raw_text[:25000],
                )
                warnings.append(
                    "Review every extracted field carefully before saving to your profile."
                )
                return ResumeParseDraftOut(
                    filename=filename,
                    extracted_text=raw_text[:25000],
                    suggested_profile=draft,
                    parser_method="gemini",
                    warnings=warnings,
                )
            except Exception as exc:
                logger.warning(
                    "Gemini resume extraction failed; falling back to heuristic", error=str(exc)
                )
                warnings.append("AI extraction unavailable; used local keyword parser instead.")

        draft = heuristic_parse_resume(filename, raw_text)
        warnings.append("Please review and complete the extracted fields before saving.")
        return ResumeParseDraftOut(
            filename=filename,
            extracted_text=raw_text[:25000],
            suggested_profile=draft,
            parser_method="heuristic",
            warnings=warnings,
        )
