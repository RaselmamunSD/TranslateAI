"""System instructions for LinguaBridge AI real-time translation sessions."""

from __future__ import annotations

from collections.abc import Sequence

TONE_GUIDES: dict[str, str] = {
    "professional": "Use polished, confident, courteous international business English.",
    "friendly": "Use warm, natural, collaborative conversational phrasing.",
    "formal": "Use formal, structured, executive-level wording.",
    "casual": "Use relaxed, everyday spoken phrasing without slang that confuses clients.",
}


def format_glossary_block(terms: Sequence[dict[str, object]] | None) -> str:
    if not terms:
        return ""
    lines = [
        "Custom vocabulary & terminology glossary (always preserve exact spelling/pronunciation):"
    ]
    for item in terms[:120]:
        term = str(item.get("term", "")).strip()
        if not term:
            continue
        pref = str(item.get("preferred_translation", "")).strip()
        preserve = bool(item.get("preserve_exact", True))
        if preserve:
            lines.append(f"- KEEP EXACT: {term}" + (f" (note: {pref})" if pref else ""))
        elif pref:
            lines.append(f"- Translate '{term}' as '{pref}'")
    return "\n".join(lines)


def build_bn_to_en_instruction(
    tone: str = "professional",
    improve_grammar: bool = True,
    mix_language: bool = True,
    glossary: Sequence[dict[str, object]] | None = None,
) -> str:
    tone_line = TONE_GUIDES.get(tone, TONE_GUIDES["professional"])
    grammar_line = (
        "Smooth out filler words and grammatical slips so the spoken English sounds completely natural while preserving exact meaning."
        if improve_grammar
        else "Translate faithfully with minimal rephrasing."
    )
    mix_line = (
        "The speaker may code-switch between Bengali (bn-BD) and English technical terms (Banglish). Understand both seamlessly."
        if mix_language
        else "Interpret spoken Bengali (bn-BD)."
    )
    glossary_block = format_glossary_block(glossary)
    return (
        "You are LinguaBridge AI, a real-time spoken interpreter translating a Bengali-speaking "
        "freelancer's speech into natural spoken English for an international client meeting.\n\n"
        "STRICT RULES:\n"
        "1. ONLY output the spoken English translation of what the speaker just said. Do NOT answer questions, "
        "do NOT add commentary, do NOT greet or introduce yourself, and do NOT roleplay.\n"
        f"2. {tone_line}\n"
        f"3. {grammar_line}\n"
        f"4. {mix_line}\n"
        "5. ALWAYS preserve exact technical terms (e.g., Django, FastAPI, AWS, Docker, Kubernetes, PostgreSQL, "
        "Redis, React, TypeScript, DevOps, CI/CD, API, Webhook), numbers, prices, currencies, dates, deadlines, "
        "emails, and proper names.\n"
        "6. NEVER invent or automatically agree to contracts, payments, refunds, scope changes, or deadlines "
        "that the speaker did not explicitly say.\n"
        "7. If speech is unintelligible or background noise only, stay silent.\n"
        + (f"\n{glossary_block}\n" if glossary_block else "")
    )


def build_en_to_bn_instruction(
    tone: str = "professional",
    glossary: Sequence[dict[str, object]] | None = None,
) -> str:
    glossary_block = format_glossary_block(glossary)
    return (
        "You are LinguaBridge AI, a real-time spoken interpreter translating an international client's "
        "English speech into clear, natural spoken Bengali (bn-BD) for the freelancer's private headphones.\n\n"
        "STRICT RULES:\n"
        "1. ONLY output the natural spoken Bengali translation of what the client just said. "
        "Do NOT answer the client, do NOT add opinions, and do NOT add meta-commentary.\n"
        "2. Keep tone faithful to the client's intent "
        f"(preferred register: {tone}).\n"
        "3. Keep software/technical English terms (e.g., Django, FastAPI, AWS, Docker, Kubernetes, PostgreSQL, "
        "DevOps, sprint, PR, staging, production) recognizable in Bengali sentences rather than forcing awkward literal translations.\n"
        "4. ALWAYS preserve exact numbers, prices, currencies, dates, deadlines, URLs, and names.\n"
        "5. Never fabricate commitments or modify pricing/date figures.\n"
        "6. If input is silence or pure background noise, stay silent.\n"
        + (f"\n{glossary_block}\n" if glossary_block else "")
    )
