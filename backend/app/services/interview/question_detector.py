"""Question detection, chatter filtering, interruption & deduplication service."""

from __future__ import annotations

import hashlib
import re
import time
from collections import deque
from dataclasses import dataclass

# Strong interviewer prompt patterns (including indirect technical questions)
_QUESTION_STARTERS = re.compile(
    r"^(what|why|how|when|where|who|which|whose|can you|could you|would you|will you|"
    r"do you|did you|have you|has your|are you|is there|are there|tell me|walk me through|"
    r"explain|describe|compare|difference between|give me an example|how would you|"
    r"how do you|what happens when|suppose|imagine|let's talk about|talk about|share a time)\b",
    re.IGNORECASE,
)

_QUESTION_PHRASES = re.compile(
    r"\b(can you explain|could you explain|tell me about|walk me through|"
    r"how does|how would you|what is the difference|what are your|why did you|"
    r"have you ever|give an example|your experience with|how do you handle|"
    r"what's your|what is your|describe a situation|what would you do)\b",
    re.IGNORECASE,
)

_FOLLOW_UP_MARKERS = re.compile(
    r"^(and |also |okay,? (and|but|so) |so |but |what about|how about|why that|why not|"
    r"can you elaborate|more details|follow.?up|specifically|in that case|what if|"
    r"and how|and why|and what|could you go deeper)\b",
    re.IGNORECASE,
)

_NOISE_FILLERS = frozenset(
    {
        "uh",
        "um",
        "ah",
        "hmm",
        "okay",
        "ok",
        "yeah",
        "yes",
        "no",
        "right",
        "sure",
        "got it",
        "i see",
        "thank you",
        "thanks",
        "hello",
        "hi",
        "can you hear me",
        "sounds good",
        "nice to meet you",
        "one second",
        "hold on",
        "just a moment",
        "let me share my screen",
    }
)

_INCOMPLETE_TAILS = (
    "and",
    "or",
    "but",
    "the",
    "a",
    "an",
    "with",
    "for",
    "to",
    "of",
    "in",
    "like",
    "because",
    "so",
)


@dataclass
class DetectedQuestion:
    text: str
    is_follow_up: bool
    confidence: float
    is_long_technical: bool


class QuestionDetectionService:
    """Buffers streaming speech transcripts and emits deduplicated complete questions."""

    def __init__(
        self,
        *,
        dedupe_window_sec: float = 90.0,
        min_words: int = 4,
    ) -> None:
        self.dedupe_window_sec = dedupe_window_sec
        self.min_words = min_words
        self._buffer: list[str] = []
        self._last_chunk_ts: float = 0.0
        self._recent_hashes: deque[tuple[float, str]] = deque(maxlen=60)
        self._has_previous_question = False

    def reset(self) -> None:
        self._buffer.clear()
        self._last_chunk_ts = 0.0
        self._recent_hashes.clear()
        self._has_previous_question = False

    def _normalize(self, text: str) -> str:
        cleaned = re.sub(r"[^\w\s?']", " ", text.lower())
        return " ".join(cleaned.split())

    def _is_duplicate(self, text: str) -> bool:
        norm = self._normalize(text)
        if not norm:
            return True
        digest = hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]
        now = time.monotonic()
        for ts, old_digest in self._recent_hashes:
            if old_digest == digest and (now - ts) <= self.dedupe_window_sec:
                return True
        return False

    def _mark_seen(self, text: str) -> None:
        norm = self._normalize(text)
        digest = hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]
        self._recent_hashes.append((time.monotonic(), digest))

    def is_noise_or_chatter(self, text: str) -> bool:
        norm = self._normalize(text).rstrip("?")
        if not norm:
            return True
        if norm in _NOISE_FILLERS:
            return True
        words = norm.split()
        return len(words) < self.min_words and not (
            self._has_previous_question and _FOLLOW_UP_MARKERS.search(norm)
        )

    def looks_incomplete(self, text: str) -> bool:
        stripped = text.strip()
        if not stripped:
            return True
        if stripped.endswith("?"):
            return False
        words = self._normalize(stripped).split()
        if not words:
            return True
        return words[-1] in _INCOMPLETE_TAILS

    def classify_question(self, text: str) -> DetectedQuestion | None:
        """Inspect a complete utterance and return DetectedQuestion if it's a real question."""
        candidate = " ".join(text.split()).strip()
        if self.is_noise_or_chatter(candidate):
            return None

        has_qmark = candidate.endswith("?")
        starts_q = bool(_QUESTION_STARTERS.search(candidate))
        has_q_phrase = bool(_QUESTION_PHRASES.search(candidate))
        is_follow_up = self._has_previous_question and bool(_FOLLOW_UP_MARKERS.search(candidate))
        word_count = len(candidate.split())

        score = 0.0
        if has_qmark:
            score += 0.55
        if starts_q:
            score += 0.45
        if has_q_phrase:
            score += 0.35
        if is_follow_up:
            score += 0.30
        if word_count >= 12 and (has_q_phrase or starts_q):
            score += 0.15

        if score < 0.35:
            return None
        if self._is_duplicate(candidate):
            return None

        self._mark_seen(candidate)
        self._has_previous_question = True
        return DetectedQuestion(
            text=candidate,
            is_follow_up=is_follow_up,
            confidence=round(min(1.0, score), 2),
            is_long_technical=word_count >= 20,
        )

    def ingest_transcript(
        self,
        text: str,
        *,
        is_final: bool = False,
    ) -> DetectedQuestion | None:
        """Accumulate streaming chunks and emit when a complete question is formed."""
        cleaned = text.strip()
        if not cleaned:
            return None
        now = time.monotonic()

        # Long silence resets stale incomplete buffer
        if self._buffer and self._last_chunk_ts and (now - self._last_chunk_ts) > 8.0:
            self._buffer.clear()
        self._last_chunk_ts = now

        # Handle interviewer restarting/interrupting with a new clear question
        if is_final:
            combined = " ".join([*self._buffer, cleaned]).strip() if self._buffer else cleaned
            self._buffer.clear()
            if self.looks_incomplete(combined) and len(combined.split()) < 16:
                self._buffer.append(combined)
                return None
            result = self.classify_question(combined)
            if result:
                return result
            # Fallback: if combined had chatter prefix, check just the latest sentence
            if cleaned != combined:
                return self.classify_question(cleaned)
            return None

        # Non-final streaming chunk: buffer until question mark or turn completion
        self._buffer.append(cleaned)
        joined = " ".join(self._buffer).strip()
        if joined.endswith("?") and len(joined.split()) >= self.min_words:
            result = self.classify_question(joined)
            if result:
                self._buffer.clear()
                return result
        return None
