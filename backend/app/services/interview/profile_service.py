"""Candidate professional profile CRUD and minimal-necessary prompt projection."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.interview import CandidateProfile
from app.schemas.interview import (
    AnswerLength,
    CandidateProfileIn,
    CandidateProfileOut,
    EmploymentItem,
    ProjectItem,
)


def _safe_json_list(raw: str) -> list[object]:
    try:
        parsed = json.loads(raw or "[]")
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


class CandidateProfileService:
    """Manages editable candidate profile used as ground truth for answers."""

    async def get_or_create(self, db: AsyncSession) -> CandidateProfile:
        row = await db.get(CandidateProfile, 1)
        if row is None:
            row = CandidateProfile(id=1)
            db.add(row)
            await db.commit()
            await db.refresh(row)
        return row

    def to_schema(self, row: CandidateProfile) -> CandidateProfileOut:
        skills = [str(x) for x in _safe_json_list(row.technical_skills_json)]
        certs = [str(x) for x in _safe_json_list(row.certifications_json)]
        history = [
            EmploymentItem(**x)
            for x in _safe_json_list(row.employment_history_json)
            if isinstance(x, dict)
        ]
        projects = [
            ProjectItem(**x)
            for x in _safe_json_list(row.previous_projects_json)
            if isinstance(x, dict)
        ]
        length_val = row.preferred_answer_length
        try:
            ans_len = AnswerLength(length_val)
        except ValueError:
            ans_len = AnswerLength.SHORT
        return CandidateProfileOut(
            full_name=row.full_name,
            professional_title=row.professional_title,
            years_experience=row.years_experience,
            technical_skills=skills,
            employment_history=history,
            previous_projects=projects,
            certifications=certs,
            github_url=row.github_url,
            portfolio_url=row.portfolio_url,
            linkedin_info=row.linkedin_info,
            career_objectives=row.career_objectives,
            strengths=row.strengths,
            weaknesses=row.weaknesses,
            preferred_language=(
                row.preferred_language if row.preferred_language in ("en", "bn") else "en"
            ),
            preferred_answer_length=ans_len,
            custom_instructions=row.custom_instructions,
            resume_filename=row.resume_filename,
            raw_resume_text=row.raw_resume_text,
            updated_at=row.updated_at,
        )

    async def save(self, db: AsyncSession, payload: CandidateProfileIn) -> CandidateProfileOut:
        row = await self.get_or_create(db)
        row.full_name = payload.full_name.strip()
        row.professional_title = payload.professional_title.strip()
        row.years_experience = payload.years_experience
        row.technical_skills_json = json.dumps(
            [s.strip() for s in payload.technical_skills if s.strip()]
        )
        row.employment_history_json = json.dumps(
            [e.model_dump() for e in payload.employment_history]
        )
        row.previous_projects_json = json.dumps([p.model_dump() for p in payload.previous_projects])
        row.certifications_json = json.dumps(
            [c.strip() for c in payload.certifications if c.strip()]
        )
        row.github_url = payload.github_url.strip()
        row.portfolio_url = payload.portfolio_url.strip()
        row.linkedin_info = payload.linkedin_info.strip()
        row.career_objectives = payload.career_objectives.strip()
        row.strengths = payload.strengths.strip()
        row.weaknesses = payload.weaknesses.strip()
        row.preferred_language = payload.preferred_language
        row.preferred_answer_length = payload.preferred_answer_length.value
        row.custom_instructions = payload.custom_instructions.strip()
        row.resume_filename = payload.resume_filename.strip()
        row.raw_resume_text = payload.raw_resume_text
        row.updated_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(row)
        return self.to_schema(row)

    @staticmethod
    def build_minimal_prompt_summary(profile: CandidateProfileIn) -> str:
        """Send ONLY relevant professional facts (omit full name/links unless needed)."""
        parts: list[str] = []
        if profile.professional_title:
            parts.append(f"Title: {profile.professional_title}")
        if profile.years_experience > 0:
            parts.append(f"Years of experience: {profile.years_experience:g}")
        if profile.technical_skills:
            parts.append(f"Verified skills: {', '.join(profile.technical_skills[:40])}")
        if profile.employment_history:
            emp_lines = [
                f"  - {e.role} at {e.company} ({e.duration}): {e.highlights}".strip()
                for e in profile.employment_history[:6]
            ]
            parts.append("Employment history:\n" + "\n".join(emp_lines))
        if profile.previous_projects:
            proj_lines = [
                f"  - {p.name} [{p.stack}] ({p.role}): {p.description}".strip()
                for p in profile.previous_projects[:6]
            ]
            parts.append("Verified projects:\n" + "\n".join(proj_lines))
        if profile.certifications:
            parts.append(f"Certifications: {', '.join(profile.certifications[:12])}")
        if profile.career_objectives:
            parts.append(f"Career goals: {profile.career_objectives[:300]}")
        if profile.strengths:
            parts.append(f"Strengths: {profile.strengths[:300]}")
        if profile.weaknesses:
            parts.append(f"Areas working on: {profile.weaknesses[:300]}")
        if profile.custom_instructions:
            parts.append(f"Personal instructions: {profile.custom_instructions[:400]}")
        if not parts:
            return (
                "No candidate profile details saved yet. "
                "Do NOT invent personal history, companies, projects, or years of experience."
            )
        return "\n".join(parts)
