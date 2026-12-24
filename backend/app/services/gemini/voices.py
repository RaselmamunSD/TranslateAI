"""Catalog of supported prebuilt Gemini Live API voices.

No unauthorized voice cloning or impersonation is enabled by default.
"""

from __future__ import annotations

SUPPORTED_GEMINI_VOICES: list[dict[str, str]] = [
    {
        "name": "Kore",
        "style": "Firm & Clear",
        "description": "Balanced, articulate, and confident — ideal for technical freelancer calls.",
        "recommended_for": "Outgoing English (Client Calls)",
    },
    {
        "name": "Zephyr",
        "style": "Bright & Natural",
        "description": "Warm, clear, and easy to follow at conversational speed.",
        "recommended_for": "Incoming Bengali (Private Headphones)",
    },
    {
        "name": "Orus",
        "style": "Firm & Executive",
        "description": "Composed lower-mid voice well suited for formal client presentations.",
        "recommended_for": "Outgoing English (Formal Meetings)",
    },
    {
        "name": "Puck",
        "style": "Upbeat & Friendly",
        "description": "Energetic and approachable voice for casual discovery calls.",
        "recommended_for": "Outgoing English (Casual Calls)",
    },
    {
        "name": "Charon",
        "style": "Informative & Calm",
        "description": "Steady narration tone that keeps numbers and deadlines distinct.",
        "recommended_for": "Both Directions",
    },
    {
        "name": "Aoede",
        "style": "Breezy & Smooth",
        "description": "Natural flow with relaxed pacing for longer meetings.",
        "recommended_for": "Incoming Bengali",
    },
    {
        "name": "Umbriel",
        "style": "Easy-going & Clear",
        "description": "Soft, non-fatiguing voice designed for extended headphone listening.",
        "recommended_for": "Incoming Bengali (Long Sessions)",
    },
    {
        "name": "Erinome",
        "style": "Clear & Neutral",
        "description": "Minimal coloration for accurate technical terminology delivery.",
        "recommended_for": "Technical Standups",
    },
    {
        "name": "Schedar",
        "style": "Even & Professional",
        "description": "Consistent volume and cadence across mixed BN/EN phrasing.",
        "recommended_for": "Outgoing English (Engineering)",
    },
    {
        "name": "Autonoe",
        "style": "Bright & Crisp",
        "description": "High intelligibility even in noisy workspaces.",
        "recommended_for": "Outgoing English",
    },
]

SUPPORTED_VOICE_NAMES = frozenset(v["name"] for v in SUPPORTED_GEMINI_VOICES)


def normalize_voice_name(voice: str | None, default: str = "Kore") -> str:
    if voice and voice in SUPPORTED_VOICE_NAMES:
        return voice
    return default
