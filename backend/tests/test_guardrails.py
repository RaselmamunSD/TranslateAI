"""Tests for translation safety guardrails, commitment checks, and numeric checks."""

from __future__ import annotations

from app.services.translation.guardrails import analyze_translation_safety


def test_sensitive_info_triggers_preview() -> None:
    report = analyze_translation_safety(
        "আমার ইমেইল john@example.com",
        "My email is john@example.com",
        preview_sensitive_info=True,
    )
    assert report.requires_preview is True
    assert "email" in report.sensitive_hits


def test_commitment_language_never_auto_agrees() -> None:
    report = analyze_translation_safety(
        "আমি ৫০০ ডলারে এগ্রি করছি",
        "I agree to $500 final price.",
        preview_sensitive_info=True,
    )
    assert report.has_commitment_risk is True
    assert report.requires_preview is True


def test_numeric_mismatch_warning() -> None:
    report = analyze_translation_safety(
        "প্রজেক্টের বাজেট ১২০০ ডলার",
        "The project budget is $1500.",
        warn_uncertain_numbers=True,
    )
    assert "1200" in report.uncertain_numbers
    assert "1500" in report.uncertain_numbers
    assert any("numbers" in w.lower() for w in report.warnings)


def test_matching_bengali_and_english_numbers_pass() -> None:
    report = analyze_translation_safety(
        "আমাদের ডেডলাইন ১৫ তারিখ এবং বাজেট ৫০০ ডলার",
        "Our deadline is the 15th and the budget is $500.",
        warn_uncertain_numbers=True,
    )
    assert report.uncertain_numbers == []
    assert report.has_commitment_risk is False
