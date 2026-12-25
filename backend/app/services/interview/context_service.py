"""Interview conversation memory window & profile consistency checker."""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass

from app.schemas.interview import CandidateProfileIn


@dataclass
class ContextTurn:
    question: str
    answer: str
    is_follow_up: bool = False


class InterviewContextService:
    """Tracks recent Q&A pairs inside a configurable memory window."""

    def __init__(self, window_size: int = 8) -> None:
        self.window_size = max(1, min(30, window_size))
        self._turns: deque[ContextTurn] = deque(maxlen=self.window_size)

    def configure(self, window_size: int) -> None:
        new_size = max(1, min(30, window_size))
        if new_size != self.window_size:
            existing = list(self._turns)[-new_size:]
            self.window_size = new_size
            self._turns = deque(existing, maxlen=new_size)

    def reset(self) -> None:
        self._turns.clear()

    def add_turn(self, question: str, answer: str, *, is_follow_up: bool = False) -> None:
        self._turns.append(
            ContextTurn(
                question=question.strip(),
                answer=answer.strip(),
                is_follow_up=is_follow_up,
            )
        )

    def recent_turns(self) -> list[ContextTurn]:
        return list(self._turns)

    def build_context_summary(self) -> str:
        if not self._turns:
            return "No previous questions yet in this session."
        lines: list[str] = []
        for idx, turn in enumerate(self._turns, start=1):
            tag = " [Follow-up]" if turn.is_follow_up else ""
            ans_preview = turn.answer[:240] + ("..." if len(turn.answer) > 240 else "")
            lines.append(f"Q{idx}{tag}: {turn.question}\nA{idx}: {ans_preview}")
        return "\n".join(lines)

    def check_profile_consistency(
        self,
        question: str,
        answer: str,
        profile: CandidateProfileIn,
    ) -> list[str]:
        """Flag potential contradictions or unverified claims against candidate profile."""
        warnings: list[str] = []
        low_answer = answer.lower()

        # Check years of experience claims vs profile
        if profile.years_experience > 0:
            for match in re.findall(r"\b(\d+(?:\.\d+)?)\s*\+?\s*years?\b", low_answer):
                try:
                    claimed = float(match)
                except ValueError:
                    continue
                if (
                    abs(claimed - profile.years_experience) >= 1.5
                    and claimed > profile.years_experience
                ):
                    warnings.append(
                        f"Answer mentions '{claimed:g} years', which exceeds your saved profile "
                        f"({profile.years_experience:g} years). Please verify before speaking."
                    )
                    break

        # Check certification claims if profile has none
        if not profile.certifications and re.search(
            r"\b(i am certified|i hold a certification|aws certified|google cloud certified)\b",
            low_answer,
        ):
            warnings.append(
                "Answer mentions a certification, but none are listed in your Interview Profile."
            )

        # Check explicit experience question with empty profile
        if (
            re.search(
                r"\b(tell me about your|your experience|previous project|last company)\b",
                question.lower(),
            )
            and not profile.employment_history
            and not profile.previous_projects
        ):
            warnings.append(
                "No employment history or projects saved in your profile yet. "
                "Update your Interview Profile for grounded personal examples."
            )

        return warnings
