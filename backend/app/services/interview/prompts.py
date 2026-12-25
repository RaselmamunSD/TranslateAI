"""Prompt templates for the AI Interview Assistant.

Every prompt enforces strict truthfulness:
- NEVER invent experience, employers, certifications, projects, salaries, or achievements.
- Suggest an honest alternative response when the candidate's profile lacks direct experience.
- Keep spoken English clear, concise, and easy for a non-native speaker to pronounce.
"""

from __future__ import annotations

INTERVIEW_TYPE_LABELS: dict[str, str] = {
    "hr": "HR Interview",
    "behavioral": "Behavioral Interview",
    "technical": "Technical Interview",
    "devops": "DevOps Interview",
    "backend": "Backend Developer Interview",
    "python": "Python Interview",
    "django": "Django Interview",
    "fastapi": "FastAPI Interview",
    "aws": "AWS Interview",
    "system_design": "System Design Interview",
    "freelance_discovery": "Freelance Client Discovery Call",
    "project_discussion": "Project Discussion",
    "salary_negotiation": "Salary Negotiation",
    "custom": "Custom Interview",
}

LENGTH_RULES: dict[str, str] = {
    "short": "Keep the answer SHORT: exactly 1 to 2 clear, natural spoken sentences.",
    "medium": "Keep the answer MEDIUM: 3 to 5 clear, natural spoken sentences.",
    "detailed": "Provide a DETAILED answer: 6 to 10 clear, well-structured spoken sentences.",
}

TONE_RULES: dict[str, str] = {
    "professional": "Use confident, polite, clear professional English.",
    "friendly": "Use warm, approachable, conversational English.",
    "formal": "Use formal, structured executive English.",
    "casual": "Use relaxed, natural everyday spoken English.",
}


def build_streaming_answer_prompt(
    *,
    interview_type: str,
    target_role: str,
    job_description: str,
    display_mode: str,
    answer_length: str,
    tone: str,
    profile_summary: str,
    context_summary: str,
    question: str,
    consistency_warnings: list[str] | None = None,
) -> tuple[str, str]:
    """Return (system_instruction, user_prompt) for fast streaming English answer generation."""
    cat_label = INTERVIEW_TYPE_LABELS.get(interview_type, "Technical Interview")
    len_rule = LENGTH_RULES.get(answer_length, LENGTH_RULES["short"])
    tone_rule = TONE_RULES.get(tone, TONE_RULES["professional"])

    mode_rule = {
        "quick": "Output ONLY the ready-to-speak English answer. No headings, no bullet points, no preamble.",
        "learning": "Output a natural, easy-to-pronounce spoken English answer with clear everyday vocabulary.",
        "technical": (
            "Structure concisely for a technical question: give a simple direct answer first, "
            "then a brief practical explanation. Include a personal project example ONLY if present in the candidate profile."
        ),
        "star": (
            "If this is a behavioral/experience question, structure naturally with "
            "Situation, Task, Action, and Result labels on separate lines. "
            "ONLY use real experiences present in the candidate profile; otherwise offer an honest learning/approach response."
        ),
    }.get(display_mode, LENGTH_RULES["short"])

    warning_block = ""
    if consistency_warnings:
        warning_block = "\nCONSISTENCY REMINDERS:\n" + "\n".join(
            f"- {w}" for w in consistency_warnings
        )

    system_instruction = (
        "You are an ethical real-time interview coach helping a Bengali-speaking candidate "
        f"prepare/answer during a {cat_label}.\n\n"
        "NON-NEGOTIABLE RULES:\n"
        f"1. {len_rule}\n"
        f"2. {tone_rule}\n"
        f"3. {mode_rule}\n"
        "4. Use simple, grammatically correct, natural spoken English that is easy for a non-native speaker to pronounce.\n"
        "5. NEVER invent or exaggerate employers, years of experience, certifications, projects, production metrics, "
        "salary history, or achievements not explicitly supported by the CANDIDATE PROFILE below.\n"
        "6. If the question asks about personal experience that is missing from the profile, give an honest, "
        "confident alternative (e.g., explain the concept, mention related verified skills, or state willingness to ramp up quickly).\n"
        "7. Do NOT repeat answers already given in RECENT CONTEXT.\n"
        f"{warning_block}"
    )

    jd_excerpt = (
        f"\nTARGET JOB DESCRIPTION (excerpt):\n{job_description[:2000]}\n"
        if job_description.strip()
        else ""
    )
    user_prompt = (
        f"TARGET ROLE: {target_role or cat_label}\n"
        f"{jd_excerpt}\n"
        f"CANDIDATE PROFILE (verified facts only):\n{profile_summary}\n\n"
        f"RECENT INTERVIEW CONTEXT:\n{context_summary}\n\n"
        f"INTERVIEWER QUESTION:\n{question}\n\n"
        "Generate the spoken English answer now:"
    )
    return system_instruction, user_prompt


def build_metadata_prompt(
    *,
    question: str,
    answer_english: str,
    display_mode: str,
    include_bn_explanation: bool = True,
) -> str:
    """Build JSON extraction prompt for Bengali translation, keywords, follow-ups, and STAR."""
    return (
        "Analyze the interview question and drafted answer. Respond ONLY with valid JSON containing keys:\n"
        '- "question_bengali": natural Bengali (bn-BD) translation of the interviewer question\n'
        '- "answer_bengali": '
        + (
            "clear, short Bengali (bn-BD) explanation of what the English answer means\n"
            if include_bn_explanation
            else '"" (empty string)\n'
        )
        + '- "technical_explanation": concise 1-2 sentence technical note (or "" if non-technical)\n'
        '- "keywords": array of up to 8 important technical or vocabulary keywords\n'
        '- "follow_ups": array of up to 3 realistic interviewer follow-up questions\n'
        + (
            '- "star_breakdown": object with keys "situation", "task", "action", "result" (strings)\n'
            if display_mode == "star"
            else '- "star_breakdown": {}\n'
        )
        + f"\nQUESTION:\n{question}\n\nANSWER:\n{answer_english}\n"
    )


def build_transform_prompt(
    *,
    action: str,
    question: str,
    current_answer: str,
    tone: str,
    profile_summary: str,
) -> tuple[str, str]:
    instructions = {
        "regenerate": "Provide a fresh, equally concise, natural spoken English answer grounded strictly in the profile.",
        "shorten": "Shorten the answer to 1-2 crisp, easy-to-speak sentences without losing accuracy.",
        "expand": "Expand the answer to 5-7 clear spoken sentences with a practical explanation, without inventing facts.",
        "simplify": "Rewrite in simpler, easier-to-pronounce everyday English while keeping technical terms exact.",
        "explain_bn": "Explain the key meaning and speaking tips of this English answer in clear, natural Bengali (bn-BD).",
    }
    task = instructions.get(action, instructions["regenerate"])
    sys_prompt = (
        f"You are an ethical interview coach. Tone: {TONE_RULES.get(tone, TONE_RULES['professional'])}. "
        "NEVER fabricate employers, projects, certifications, metrics, or years of experience."
    )
    user_prompt = (
        f"TASK: {task}\n\n"
        f"CANDIDATE PROFILE:\n{profile_summary}\n\n"
        f"QUESTION:\n{question}\n\n"
        f"CURRENT ANSWER:\n{current_answer}\n"
    )
    return sys_prompt, user_prompt


def build_resume_extract_prompt(raw_text: str) -> str:
    return (
        "Extract ONLY facts explicitly stated in this resume text into valid JSON. "
        "Never guess or invent missing details. Return JSON with keys:\n"
        '"full_name", "professional_title", "years_experience" (number), '
        '"technical_skills" (string[]), '
        '"employment_history" ([{"company","role","duration","highlights"}]), '
        '"previous_projects" ([{"name","stack","description","role"}]), '
        '"certifications" (string[]), "github_url", "portfolio_url", '
        '"career_objectives", "strengths".\n\n'
        f"RESUME TEXT:\n{raw_text[:12000]}"
    )


def build_mock_question_prompt(
    *,
    interview_type: str,
    target_role: str,
    job_description: str,
    difficulty: str,
    previous_questions: list[str],
    profile_summary: str,
) -> str:
    cat = INTERVIEW_TYPE_LABELS.get(interview_type, "Technical Interview")
    prev = "\n".join(f"- {q}" for q in previous_questions[-10:]) or "None yet."
    jd = f"\nJOB DESCRIPTION:\n{job_description[:1800]}\n" if job_description.strip() else ""
    return (
        f"You are conducting a realistic {difficulty} {cat} for a {target_role} position.\n"
        f"Ask ONE new, clear, spoken interview question (do NOT repeat previous questions).\n"
        "Respond ONLY with valid JSON: "
        '{"question": "...", "question_bengali": "...", "topic": "...", "is_follow_up": false}\n'
        f"{jd}\nCANDIDATE PROFILE:\n{profile_summary}\n\n"
        f"PREVIOUS QUESTIONS:\n{prev}"
    )


def build_mock_evaluate_prompt(
    *,
    question: str,
    candidate_answer: str,
    interview_type: str,
    target_role: str,
    profile_summary: str,
) -> str:
    cat = INTERVIEW_TYPE_LABELS.get(interview_type, "Technical Interview")
    return (
        f"Evaluate this candidate's answer for a {cat} ({target_role}).\n"
        "Be constructive, honest, and NEVER invent candidate experience.\n"
        "Respond ONLY with valid JSON having keys:\n"
        '- "score": integer 1-10\n'
        '- "grammar_feedback": short note on grammar and clarity\n'
        '- "technical_accuracy": note highlighting any inaccurate or missing technical points\n'
        '- "better_answer_english": concise, natural, improved spoken English answer\n'
        '- "feedback_bengali": helpful encouraging coaching feedback in Bengali (bn-BD)\n'
        '- "follow_up_question": one realistic personalized follow-up question\n\n'
        f"PROFILE:\n{profile_summary}\n\n"
        f"QUESTION:\n{question}\n\n"
        f"CANDIDATE ANSWER:\n{candidate_answer}\n"
    )


def build_mock_summary_prompt(
    *,
    interview_type: str,
    target_role: str,
    qa_pairs: list[dict[str, str]],
) -> str:
    cat = INTERVIEW_TYPE_LABELS.get(interview_type, "Technical Interview")
    transcript = "\n\n".join(
        f"Q{i+1}: {p.get('question', '')}\nA{i+1}: {p.get('answer', '')}"
        for i, p in enumerate(qa_pairs[:20])
    )
    return (
        f"Summarize this mock {cat} performance for {target_role}.\n"
        "Respond ONLY with valid JSON having keys:\n"
        '- "overall_score": integer 1-10\n'
        '- "summary": concise English assessment paragraph\n'
        '- "summary_bengali": concise Bengali (bn-BD) summary\n'
        '- "strengths": string[]\n'
        '- "areas_to_improve": string[]\n'
        '- "recommended_next_steps": string[]\n\n'
        f"MOCK INTERVIEW:\n{transcript}"
    )
