"""Safety guardrails for professional freelancer meetings.

Detects:
- Sensitive information (emails, phone numbers, card/account digits, API keys)
- Contractual/payment/deadline commitment language (never auto-agreed!)
- Numeric discrepancies / uncertain critical numbers between source & translation
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+?\d[\d\-\s()]{7,}\d)")
_CARD_OR_ACCOUNT_RE = re.compile(r"\b(?:\d[ \-]?){13,19}\b")
_SECRET_RE = re.compile(r"\b(?:AIza[0-9A-Za-z_\-]{12,}|sk-[0-9A-Za-z]{16,}|ghp_[0-9A-Za-z]{20,})\b")

_NUMBER_RE = re.compile(r"(?:\$|USD|BDT|৳|€|£)?\s?\d+(?:[.,]\d+)?%?", re.IGNORECASE)

_COMMITMENT_PATTERNS = [
    re.compile(
        r"\b(i agree|we agree|i accept|deal|guaranteed|guarantee|final price|signed|contract approved)\b",
        re.I,
    ),
    re.compile(
        r"\b(i will refund|full refund|free of charge|definitely by|promise to deliver)\b", re.I
    ),
    re.compile(r"(এগ্রি|রাজি|গ্যারান্টি|ফাইনাল প্রাইস|রিফান্ড|চুক্তি|অবশ্যই ডেলিভারি)"),
]

_SENSITIVE_TERMS = re.compile(
    r"\b(bank account|routing number|swift code|passport|nid|password|otp|pin code|api key|credit card|payoneer|wise)\b",
    re.I,
)

# Normalize Bengali digits (০-৯) to ASCII digits (0-9) for number comparison
_BN_DIGIT_MAP = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


@dataclass
class GuardrailReport:
    warnings: list[str] = field(default_factory=list)
    requires_preview: bool = False
    has_commitment_risk: bool = False
    uncertain_numbers: list[str] = field(default_factory=list)
    sensitive_hits: list[str] = field(default_factory=list)


def _extract_normalized_numbers(text: str) -> set[str]:
    normalized = text.translate(_BN_DIGIT_MAP)
    hits = set()
    for match in _NUMBER_RE.findall(normalized):
        digits = re.sub(r"[^\d.]", "", match)
        if digits:
            hits.add(digits)
    return hits


def analyze_translation_safety(
    source_text: str,
    translated_text: str,
    *,
    preview_sensitive_info: bool = True,
    warn_uncertain_numbers: bool = True,
) -> GuardrailReport:
    """Inspect source and translated utterances before delivery to client."""
    report = GuardrailReport()
    combined = f"{source_text}\n{translated_text}"

    # 1. Sensitive information check
    if _EMAIL_RE.search(combined):
        report.sensitive_hits.append("email")
    if _PHONE_RE.search(combined):
        report.sensitive_hits.append("phone")
    if _CARD_OR_ACCOUNT_RE.search(combined):
        report.sensitive_hits.append("card_or_account_number")
    if _SECRET_RE.search(combined):
        report.sensitive_hits.append("credential_or_api_key")
    if _SENSITIVE_TERMS.search(combined):
        report.sensitive_hits.append("sensitive_financial_term")

    if report.sensitive_hits:
        hits = ", ".join(sorted(set(report.sensitive_hits)))
        report.warnings.append(f"Sensitive information detected ({hits}). Verify before sharing.")
        if preview_sensitive_info:
            report.requires_preview = True

    # 2. Contractual / payment / deadline commitment check
    for pat in _COMMITMENT_PATTERNS:
        if pat.search(combined):
            report.has_commitment_risk = True
            report.warnings.append(
                "Commitment language detected (contract, payment, refund, or firm deadline). "
                "LinguaBridge AI never auto-agrees on your behalf — please confirm manually."
            )
            report.requires_preview = True
            break

    # 3. Important numbers / prices mismatch check
    if warn_uncertain_numbers and source_text.strip() and translated_text.strip():
        src_nums = _extract_normalized_numbers(source_text)
        tgt_nums = _extract_normalized_numbers(translated_text)
        missing_in_target = sorted(src_nums - tgt_nums)
        extra_in_target = sorted(tgt_nums - src_nums)
        if missing_in_target or extra_in_target:
            report.uncertain_numbers = sorted(set(missing_in_target + extra_in_target))
            report.warnings.append(
                f"Please double-check important numbers/prices: {', '.join(report.uncertain_numbers)}"
            )

    return report
