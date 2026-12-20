"""LinkedIn Bio & Headline generation engine.

Provides a rich deterministic generator that works out-of-the-box with zero
external API keys, plus optional enhancement via OpenAI or Gemini APIs when
configured through environment variables.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any

import requests

LINKEDIN_BIO_MAX = 2600
LINKEDIN_HEADLINE_MAX = 220

VALID_STAGES = {
    "student": "Student / Recent Graduate",
    "early": "Early Career (1–3 years)",
    "mid": "Mid-Level (3–7 years)",
    "senior": "Senior (7–12 years)",
    "executive": "Executive / Founder (12+ years)",
}

VALID_TONES = {
    "professional": "Professional",
    "conversational": "Conversational",
    "bold": "Bold & Punchy",
    "storytelling": "Storytelling",
    "executive": "Executive",
    "creative": "Creative",
}

VALID_FORMATS = {
    "balanced": "Hook + Story + Value",
    "bullets": "Scannable Bullets",
    "crisp": "Short & Direct",
    "psv": "Problem → Solution → Proof",
}

VALID_LENGTHS = {
    "short": {"label": "Short (~600 chars)", "target": 620},
    "medium": {"label": "Medium (~1,200 chars)", "target": 1250},
    "long": {"label": "Long (~2,000 chars)", "target": 2000},
}

VALID_EMOJIS = {"none", "subtle", "expressive"}
VALID_PERSPECTIVES = {"first", "third"}

VALID_AUDIENCES = {
    "recruiters": "Recruiters & Hiring Managers",
    "clients": "Clients & Founders",
    "investors": "Investors & Advisors",
    "peers": "Peers & Industry Network",
    "general": "Broad Professional Audience",
}

VALID_CTAS = {
    "open_to_roles": "Open to new roles",
    "consulting": "Freelance & consulting",
    "networking": "Networking & ideas",
    "speaking": "Speaking & collaborations",
    "custom": "Custom call-to-action",
}


@dataclass
class BioRequest:
    role: str
    industry: str
    name: str = ""
    stage: str = "mid"
    skills: list[str] = field(default_factory=list)
    achievements: list[str] = field(default_factory=list)
    audience: str = "recruiters"
    tone: str = "professional"
    bio_format: str = "balanced"
    length: str = "medium"
    perspective: str = "first"
    emoji_level: str = "subtle"
    cta_type: str = "open_to_roles"
    custom_cta: str = ""
    keywords: list[str] = field(default_factory=list)
    passion: str = ""


def _clean_text(value: Any, max_len: int = 300) -> str:
    if value is None:
        return ""
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text[:max_len]


def _clean_list(value: Any, max_items: int = 12, max_item_len: int = 200) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        raw = re.split(r"[\n,;]+", value)
    elif isinstance(value, list):
        raw = [str(item) for item in value]
    else:
        return []

    seen: set[str] = set()
    cleaned: list[str] = []
    for item in raw:
        text = re.sub(r"\s+", " ", item).strip(" •-*-\t")
        if not text:
            continue
        text = text[:max_item_len]
        key = text.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(text)
        if len(cleaned) >= max_items:
            break
    return cleaned


def validate_and_parse_request(payload: dict[str, Any]) -> tuple[BioRequest | None, dict[str, str]]:
    """Validate API input and return either a BioRequest or field error map."""
    if not isinstance(payload, dict):
        return None, {"form": "Request body must be a valid JSON object."}

    errors: dict[str, str] = {}

    role = _clean_text(payload.get("role"), 100)
    if not role or len(role) < 2:
        errors["role"] = "Please enter your current or target role (at least 2 characters)."

    industry = _clean_text(payload.get("industry"), 80)
    if not industry or len(industry) < 2:
        errors["industry"] = "Please enter your industry or domain."

    name = _clean_text(payload.get("name"), 80)
    stage = _clean_text(payload.get("stage"), 30).lower() or "mid"
    if stage not in VALID_STAGES:
        errors["stage"] = "Selected career stage is invalid."

    tone = _clean_text(payload.get("tone"), 30).lower() or "professional"
    if tone not in VALID_TONES:
        errors["tone"] = "Selected tone is invalid."

    bio_format = _clean_text(payload.get("format"), 30).lower() or "balanced"
    if bio_format not in VALID_FORMATS:
        errors["format"] = "Selected bio format is invalid."

    length = _clean_text(payload.get("length"), 20).lower() or "medium"
    if length not in VALID_LENGTHS:
        errors["length"] = "Selected bio length is invalid."

    perspective = _clean_text(payload.get("perspective"), 10).lower() or "first"
    if perspective not in VALID_PERSPECTIVES:
        errors["perspective"] = "Perspective must be 'first' or 'third'."

    emoji_level = _clean_text(payload.get("emoji_level"), 20).lower() or "subtle"
    if emoji_level not in VALID_EMOJIS:
        errors["emoji_level"] = "Invalid emoji level."

    audience = _clean_text(payload.get("audience"), 30).lower() or "recruiters"
    if audience not in VALID_AUDIENCES:
        errors["audience"] = "Selected audience is invalid."

    cta_type = _clean_text(payload.get("cta_type"), 30).lower() or "open_to_roles"
    if cta_type not in VALID_CTAS:
        errors["cta_type"] = "Selected call-to-action is invalid."

    custom_cta = _clean_text(payload.get("custom_cta"), 220)
    if cta_type == "custom" and not custom_cta:
        errors["custom_cta"] = "Please enter your custom call-to-action message."

    skills = _clean_list(payload.get("skills"), max_items=12, max_item_len=50)
    achievements = _clean_list(
        payload.get("achievements"), max_items=6, max_item_len=240
    )
    # Achievements may contain commas inside numbers/sentences, so prefer newline splitting if string.
    raw_ach = payload.get("achievements")
    if isinstance(raw_ach, str):
        ach_lines = []
        seen_ach: set[str] = set()
        for line in raw_ach.splitlines():
            cleaned = re.sub(r"\s+", " ", line).strip(" •-*\t")
            if cleaned and cleaned.lower() not in seen_ach:
                seen_ach.add(cleaned.lower())
                ach_lines.append(cleaned[:240])
            if len(ach_lines) >= 6:
                break
        achievements = ach_lines

    keywords = _clean_list(payload.get("keywords"), max_items=10, max_item_len=40)
    passion = _clean_text(payload.get("passion"), 220)

    if errors:
        return None, errors

    return (
        BioRequest(
            role=role,
            industry=industry,
            name=name,
            stage=stage,
            skills=skills,
            achievements=achievements,
            audience=audience,
            tone=tone,
            bio_format=bio_format,
            length=length,
            perspective=perspective,
            emoji_level=emoji_level,
            cta_type=cta_type,
            custom_cta=custom_cta,
            keywords=keywords,
            passion=passion,
        ),
        {},
    )


def _emoji(level: str, subtle: str, expressive: str | None = None) -> str:
    if level == "none":
        return ""
    if level == "subtle":
        return f"{subtle} "
    return f"{expressive or subtle} "


def _bullet(level: str) -> str:
    if level == "none":
        return "•"
    if level == "subtle":
        return "▸"
    return "✨"


def _human_join(items: list[str], max_items: int = 4) -> str:
    subset = [i for i in items if i][:max_items]
    if not subset:
        return ""
    if len(subset) == 1:
        return subset[0]
    if len(subset) == 2:
        return f"{subset[0]} and {subset[1]}"
    return f"{', '.join(subset[:-1])}, and {subset[-1]}"


def _pronouns(req: BioRequest) -> dict[str, str]:
    if req.perspective == "third":
        subject = req.name if req.name else f"This {req.role}"
        return {
            "I": subject,
            "I_am": f"{subject} is",
            "I_have": f"{subject} has",
            "I_bring": f"{subject} brings",
            "I_focus": f"{subject} focuses",
            "I_help": f"{subject} helps",
            "I_thrive": f"{subject} thrives",
            "I_partner": f"{subject} partners",
            "I_love": f"{subject} loves",
            "I_believe": f"{subject} believes",
            "I_build": f"{subject} builds",
            "I_am_cap": f"{subject} is",
            "my": "their",
            "My": "Their",
            "me": req.name if req.name else "them",
            "myself": "themselves",
            "verb_s": "s",
        }
    return {
        "I": "I",
        "I_am": "I'm",
        "I_have": "I've",
        "I_bring": "I bring",
        "I_focus": "I focus",
        "I_help": "I help",
        "I_thrive": "I thrive",
        "I_partner": "I partner",
        "I_love": "I love",
        "I_believe": "I believe",
        "I_build": "I build",
        "I_am_cap": "I'm",
        "my": "my",
        "My": "My",
        "me": "me",
        "myself": "myself",
        "verb_s": "",
    }


def _experience_phrase(stage: str) -> str:
    mapping = {
        "student": "emerging",
        "early": "growing",
        "mid": "results-driven",
        "senior": "seasoned",
        "executive": "strategic",
    }
    return mapping.get(stage, "results-driven")


def _stage_background(stage: str, role: str, industry: str, p: dict[str, str]) -> str:
    if stage == "student":
        return (
            f"As an emerging {role} stepping into {industry}, {p['I']} combine{p['verb_s']} fresh analytical "
            f"thinking with hands-on project experience and a relentless curiosity to learn fast."
        )
    if stage == "early":
        return (
            f"Early in {p['my']} career as a {role} in {industry}, {p['I_have']} focused on "
            f"building strong fundamentals, delivering reliable work, and turning complex briefs into clear outcomes."
        )
    if stage == "mid":
        return (
            f"Over the past several years as a {role} in {industry}, {p['I_have']} worked across "
            f"fast-moving teams to ship high-impact initiatives that balance user value with business goals."
        )
    if stage == "senior":
        return (
            f"With deep experience as a {role} across {industry}, {p['I_have']} led cross-functional "
            f"initiatives, mentored high-performing peers, and scaled systems that deliver lasting business impact."
        )
    return (
        f"As an executive {role} in {industry}, {p['I_have']} guided strategy, scaled organizations, "
        f"and aligned product, operations, and leadership teams around measurable growth."
    )


def _audience_value(audience: str, industry: str, p: dict[str, str]) -> str:
    mapping = {
        "recruiters": (
            f"If your team needs someone who communicates clearly, executes with ownership, "
            f"and raises the bar in {industry}, let's talk."
        ),
        "clients": (
            f"{p['I_partner']} with founders and leaders in {industry} who want practical strategy, "
            f"clean execution, and measurable ROI—without the fluff."
        ),
        "investors": (
            f"{p['I_focus']} on durable fundamentals, sharp capital efficiency, and building "
            f"scalable advantages in {industry}."
        ),
        "peers": (
            f"{p['I_love']} trading notes with fellow builders, practitioners, and curious minds "
            f"shaping the future of {industry}."
        ),
        "general": (
            f"At the end of the day, {p['I_believe']} great work in {industry} comes from "
            f"empathy, clarity, and consistent execution."
        ),
    }
    return mapping.get(audience, mapping["general"])


def _cta_line(req: BioRequest, p: dict[str, str]) -> str:
    if req.cta_type == "custom" and req.custom_cta:
        return f"{_emoji(req.emoji_level, '→', '📩')}{req.custom_cta}"

    target = "let's connect!"
    mapping = {
        "open_to_roles": (
            f"{_emoji(req.emoji_level, '→', '📬')}Open to new {req.role} opportunities "
            f"and impactful conversations in {req.industry}. Send {p['me']} a DM—{target}"
        ),
        "consulting": (
            f"{_emoji(req.emoji_level, '→', '🤝')}Available for select advisory, freelance, "
            f"and consulting engagements in {req.industry}. Reach out via DM to explore how we can work together."
        ),
        "networking": (
            f"{_emoji(req.emoji_level, '→', '💬')}Always happy to connect with peers and builders "
            f"in {req.industry}. Feel free to send a note and say hello!"
        ),
        "speaking": (
            f"{_emoji(req.emoji_level, '→', '🎤')}Open to speaking engagements, panels, podcasts, "
            f"and thought-leadership collaborations in {req.industry}. Drop {p['me']} a message!"
        ),
    }
    return mapping.get(req.cta_type, f"Let's connect and build something meaningful in {req.industry}.")


def _build_hook(req: BioRequest, variant: int, p: dict[str, str]) -> str:
    skill_lead = _human_join(req.skills, 2) if req.skills else req.industry
    adj = _experience_phrase(req.stage)
    passion_snippet = req.passion.rstrip(".") if req.passion else f"turning bold ideas in {req.industry} into real outcomes"

    hooks_by_tone = {
        "professional": [
            f"{p['I_am_cap']} a {adj} {req.role} helping teams in {req.industry} deliver measurable results through {skill_lead}.",
            f"In {req.industry}, clarity and execution win. That's what {p['I_bring']} to every project as a {req.role}.",
            f"Great work happens at the intersection of {skill_lead} and real-world impact.",
        ],
        "conversational": [
            f"Here's the short version: {p['I_love']} {passion_snippet}.",
            f"Most days, you'll find {p['me']} digging into {skill_lead} and figuring out how to make {req.industry} work smarter.",
            f"If we haven't met yet—hi, {p['I_am']} {req.name or f'a {req.role}'}, and {p['I']} genuinely enjoy{p['verb_s']} solving messy problems in {req.industry}.",
        ],
        "bold": [
            f"Good strategy is useless without execution. {p['I']} deliver{p['verb_s']} both.",
            f"{req.industry} doesn't need more noise—it needs {req.role}s who ship outcomes.",
            f"Less talk. More impact. That's {p['my']} operating principle in {req.industry}.",
        ],
        "storytelling": [
            f"Every meaningful breakthrough {p['I_have']} been part of started with the same question: how can we make this simpler and better?",
            f"When {p['I']} first started in {req.industry}, {p['I']} quickly realized that tools change fast—but solving real human problems never goes out of style.",
            f"Behind every metric in {req.industry} is a person trying to get something done better. That's why {p['I']} chose to become a {req.role}.",
        ],
        "executive": [
            f"Driving sustainable growth and operational clarity across {req.industry}.",
            f"Turning strategic vision into repeatable execution—at scale.",
            f"Leading at the intersection of {skill_lead}, talent, and long-term business value.",
        ],
        "creative": [
            f"Part strategist, part builder, full-time problem solver in {req.industry}.",
            f"Imagine if {skill_lead} felt effortless. That's the standard {p['I']} chase{p['verb_s']} every day.",
            f"Curiosity got {p['me']} into {req.industry}. Craft and measurable impact keep {p['me']} here.",
        ],
    }

    options = hooks_by_tone.get(req.tone, hooks_by_tone["professional"])
    return options[variant % len(options)]


def _build_achievements_block(req: BioRequest, p: dict[str, str], compact: bool = False) -> str:
    bullet = _bullet(req.emoji_level)
    if req.achievements:
        header = (
            f"{_emoji(req.emoji_level, '📌', '🏆')}Selected highlights:"
            if not compact
            else "Highlights:"
        )
        items = req.achievements[: 3 if compact else 5]
        lines = [header] + [f"{bullet} {item}" for item in items]
        return "\n".join(lines)

    # Sensible default highlight block if user didn't enter specific metrics yet
    fallback_skills = req.skills[:3] if req.skills else [req.industry]
    defaults = [
        f"Applying {_human_join(fallback_skills, 2)} to solve high-priority challenges in {req.industry}.",
        f"Collaborating across stakeholders to move projects from idea to reliable delivery.",
        f"Raising quality standards through clear documentation, iteration, and measurable KPIs.",
    ]
    if compact:
        defaults = defaults[:2]
    lines = ["What you can count on:"] + [f"{bullet} {d}" for d in defaults]
    return "\n".join(lines)


def _build_skills_block(req: BioRequest, compact: bool = False) -> str:
    combined = list(req.skills)
    for kw in req.keywords:
        if kw.lower() not in {s.lower() for s in combined}:
            combined.append(kw)
    if not combined:
        return ""

    label = f"{_emoji(req.emoji_level, '⚡', '🛠️')}Core strengths:" if not compact else "Focus areas:"
    separator = " | " if req.bio_format in {"bullets", "crisp"} else " · "
    return f"{label} {separator.join(combined[:10])}"


def _build_single_bio(req: BioRequest, variant: int, p: dict[str, str]) -> dict[str, Any]:
    angles = [
        {"title": "Impact-Forward", "badge": "Recommended"},
        {"title": "Narrative & Warm", "badge": "Story Angle"},
        {"title": "Crisp & Recruiter-Ready", "badge": "Fast Scan"},
    ]
    angle = angles[variant % len(angles)]

    hook = _build_hook(req, variant, p)
    background = _stage_background(req.stage, req.role, req.industry, p)
    passion_line = (
        f"What energizes {p['me']} most: {req.passion.rstrip('.')}."
        if req.passion and variant != 2
        else ""
    )
    ach_block = _build_achievements_block(req, p, compact=(req.length == "short" or variant == 2))
    skills_block = _build_skills_block(req, compact=(req.length == "short"))
    audience_line = _audience_value(req.audience, req.industry, p)
    cta = _cta_line(req, p)

    # Assemble according to format + length + variant
    sections: list[str] = [hook]

    if req.length == "short":
        if req.achievements:
            sections.append(ach_block)
        else:
            sections.append(background)
        if skills_block:
            sections.append(skills_block)
        sections.append(cta)
    elif req.bio_format == "bullets" or variant == 2:
        sections.append(
            f"{p['I_am_cap']} a {req.role} in {req.industry} focused on clarity, execution, and measurable outcomes."
        )
        sections.append(ach_block)
        if skills_block:
            sections.append(skills_block)
        sections.append(cta)
    elif req.bio_format == "psv":
        problem = (
            f"Too many teams in {req.industry} stall between smart strategy and real execution."
        )
        solution = (
            f"As a {req.role}, {p['I_help']} bridge that gap using "
            f"{_human_join(req.skills, 3) if req.skills else 'structured problem-solving and cross-functional collaboration'}."
        )
        sections.append(f"{problem} {solution}")
        sections.append(ach_block)
        if req.length == "long":
            sections.append(background)
            if passion_line:
                sections.append(passion_line)
        if skills_block:
            sections.append(skills_block)
        sections.append(audience_line)
        sections.append(cta)
    elif req.bio_format == "crisp":
        sections.append(
            f"{background.split('.')[0]}." if "." in background else background
        )
        if req.achievements:
            top_line = f"{_bullet(req.emoji_level)} {req.achievements[0]}"
            sections.append(top_line)
        if skills_block:
            sections.append(skills_block)
        sections.append(cta)
    else:
        # Balanced: Hook + Story + Value + Proof + Skills + CTA
        sections.append(background)
        if passion_line and req.length in {"medium", "long"}:
            sections.append(passion_line)
        sections.append(ach_block)
        if req.length == "long":
            sections.append(audience_line)
        if skills_block:
            sections.append(skills_block)
        sections.append(cta)

    # Extra depth paragraph for "long" if still comfortably under target
    bio = "\n\n".join(s.strip() for s in sections if s and s.strip())
    if req.length == "long" and len(bio) < 1650:
        philosophy = (
            f"{_emoji(req.emoji_level, '💡', '🚀')}How {p['I']} work{p['verb_s']}:\n"
            f"{_bullet(req.emoji_level)} Start with the outcome, then simplify the path to get there.\n"
            f"{_bullet(req.emoji_level)} Communicate early and often so stakeholders stay aligned.\n"
            f"{_bullet(req.emoji_level)} Measure what matters, learn quickly, and iterate with intent."
        )
        # Insert philosophy before the CTA line
        parts = bio.split("\n\n")
        if len(parts) >= 2:
            parts.insert(-1, philosophy)
            bio = "\n\n".join(parts)

    # Hard cap to LinkedIn limit
    if len(bio) > LINKEDIN_BIO_MAX:
        bio = bio[: LINKEDIN_BIO_MAX - 1].rsplit(" ", 1)[0].rstrip() + "…"

    score = score_bio(bio, req)
    return {
        "id": f"bio-{variant + 1}",
        "title": angle["title"],
        "badge": angle["badge"],
        "text": bio,
        "char_count": len(bio),
        "word_count": len(bio.split()),
        "score": score,
    }


def _build_headlines(req: BioRequest) -> list[dict[str, Any]]:
    skill_pair = " · ".join(req.skills[:3]) if req.skills else req.industry
    top_metric = req.achievements[0] if req.achievements else ""
    short_metric = top_metric[:65].rstrip(" .,;") + ("…" if len(top_metric) > 65 else "") if top_metric else ""

    raw_headlines = [
        {
            "label": "Clear & Searchable",
            "text": f"{req.role} | {skill_pair} | {req.industry}",
        },
        {
            "label": "Value-Driven",
            "text": (
                f"{req.role} helping {req.industry} teams turn strategy into measurable results | "
                f"{_human_join(req.skills, 2) or req.industry}"
            ),
        },
        {
            "label": "Proof-Forward",
            "text": (
                f"{req.role} in {req.industry} | {short_metric}"
                if short_metric
                else f"{_experience_phrase(req.stage).title()} {req.role} | {req.industry} | Open to Impactful Opportunities"
            ),
        },
    ]

    headlines: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_headlines, start=1):
        text = item["text"]
        if len(text) > LINKEDIN_HEADLINE_MAX:
            text = text[: LINKEDIN_HEADLINE_MAX - 1].rsplit(" ", 1)[0].rstrip(" |·") + "…"
        headlines.append(
            {
                "id": f"headline-{idx}",
                "label": item["label"],
                "text": text,
                "char_count": len(text),
            }
        )
    return headlines


def score_bio(text: str, req: BioRequest) -> dict[str, Any]:
    """Compute a transparent quality score and actionable tips."""
    lower = text.lower()
    points = 0
    tips: list[str] = []

    # 1. Length sweet spot (400 - 2200 chars)
    if 400 <= len(text) <= 2300:
        points += 25
    elif 220 <= len(text) < 400:
        points += 15
        tips.append("Consider adding a bit more context or an extra highlight.")
    elif len(text) > 2300:
        points += 18
        tips.append("You're close to LinkedIn's 2,600-character limit.")
    else:
        points += 8
        tips.append("Expand your bio so recruiters get a clearer snapshot of your value.")

    # 2. Measurable proof / numbers
    if re.search(r"\d+%|\$\d+|\d+\+|\b\d{2,}\b", text):
        points += 25
    else:
        points += 10
        tips.append("Add a number or metric (e.g., '30% faster' or '$2M pipeline') to boost credibility.")

    # 3. Skills / keyword coverage
    all_terms = [t.lower() for t in (req.skills + req.keywords) if t]
    if all_terms:
        matched = sum(1 for t in all_terms if t in lower)
        ratio = matched / len(all_terms)
        points += round(20 * ratio)
        if ratio < 0.6:
            tips.append("Weave in a couple more role-specific keywords for LinkedIn search.")
    else:
        points += 12
        tips.append("Add 3–5 core skills to improve recruiter search visibility.")

    # 4. Call-to-action check
    if re.search(r"(connect|dm|message|reach out|email|say hello|talk|chat|collaborat)", lower):
        points += 15
    else:
        tips.append("End with a clear call-to-action inviting readers to connect or DM you.")

    # 5. Scannability (paragraphs / bullets)
    paragraphs = [p for p in text.split("\n\n") if p.strip()]
    if len(paragraphs) >= 3 or any(sym in text for sym in ("•", "▸", "✨", "-")):
        points += 15
    else:
        points += 8
        tips.append("Break long text into short paragraphs or bullets for easier scanning.")

    total = max(0, min(100, points))
    grade = "Excellent" if total >= 85 else "Strong" if total >= 70 else "Good"
    return {"total": total, "grade": grade, "tips": tips[:3]}


def get_ai_status() -> dict[str, Any]:
    """Inspect environment variables to report active mode (never exposing secrets)."""
    provider = (os.getenv("AI_PROVIDER") or "auto").strip().lower()
    gemini_key = bool(os.getenv("GEMINI_API_KEY", "").strip())
    openai_key = bool(os.getenv("OPENAI_API_KEY", "").strip())

    active = "builtin"
    label = "Built-in Smart Engine"

    if provider == "gemini" and gemini_key:
        active = "gemini"
        label = "Gemini AI"
    elif provider == "openai" and openai_key:
        active = "openai"
        label = "OpenAI"
    elif provider == "auto":
        if gemini_key:
            active = "gemini"
            label = "Gemini AI"
        elif openai_key:
            active = "openai"
            label = "OpenAI"

    return {
        "mode": active,
        "label": label,
        "ai_configured": active != "builtin",
        "model": os.getenv("AI_MODEL", "").strip() or None,
    }


def _build_ai_prompt(req: BioRequest) -> str:
    return (
        "You are an expert LinkedIn personal branding copywriter. "
        "Generate 3 distinct LinkedIn 'About' bio variations and 3 matching LinkedIn headlines "
        "based strictly on the user details below.\n\n"
        f"Role: {req.role}\n"
        f"Industry: {req.industry}\n"
        f"Name: {req.name or 'Not provided'}\n"
        f"Career Stage: {VALID_STAGES[req.stage]}\n"
        f"Skills: {', '.join(req.skills) or 'Not specified'}\n"
        f"Achievements: {' | '.join(req.achievements) or 'Not specified'}\n"
        f"Passion / Differentiator: {req.passion or 'Not specified'}\n"
        f"Target Audience: {VALID_AUDIENCES[req.audience]}\n"
        f"Tone: {VALID_TONES[req.tone]}\n"
        f"Format: {VALID_FORMATS[req.bio_format]}\n"
        f"Target Length: ~{VALID_LENGTHS[req.length]['target']} characters (max 2600)\n"
        f"Perspective: {'First-person (I/my)' if req.perspective == 'first' else 'Third-person'}\n"
        f"Emoji Level: {req.emoji_level}\n"
        f"SEO Keywords: {', '.join(req.keywords) or 'None'}\n"
        f"Call-to-action: {req.custom_cta if req.cta_type == 'custom' else VALID_CTAS[req.cta_type]}\n\n"
        "Respond ONLY with valid JSON in this exact structure:\n"
        '{"bios":[{"title":"Impact-Forward","badge":"Recommended","text":"..."},'
        '{"title":"Narrative & Warm","badge":"Story Angle","text":"..."},'
        '{"title":"Crisp & Recruiter-Ready","badge":"Fast Scan","text":"..."}],'
        '"headlines":[{"label":"Clear & Searchable","text":"..."},'
        '{"label":"Value-Driven","text":"..."},'
        '{"label":"Proof-Forward","text":"..."}]}'
    )


def _extract_json(raw: str) -> dict[str, Any]:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.DOTALL).strip()
    return json.loads(raw)


def _call_openai(prompt: str) -> dict[str, Any]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    model = os.getenv("AI_MODEL", "").strip() or "gpt-4o-mini"
    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7,
            "response_format": {"type": "json_object"},
        },
        timeout=25,
    )
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    return _extract_json(content)


def _call_gemini(prompt: str) -> dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("AI_MODEL", "").strip() or "gemini-2.0-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    resp = requests.post(
        url,
        params={"key": api_key},
        headers={"Content-Type": "application/json"},
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"},
        },
        timeout=25,
    )
    resp.raise_for_status()
    text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    return _extract_json(text)


def generate_package(req: BioRequest) -> dict[str, Any]:
    """Generate 3 LinkedIn bios and 3 matching headlines."""
    ai_status = get_ai_status()
    fallback_note = None

    if ai_status["ai_configured"]:
        try:
            prompt = _build_ai_prompt(req)
            data = _call_gemini(prompt) if ai_status["mode"] == "gemini" else _call_openai(prompt)
            bios_raw = data.get("bios", [])
            headlines_raw = data.get("headlines", [])
            if len(bios_raw) >= 1 and len(headlines_raw) >= 1:
                bios = []
                for idx, item in enumerate(bios_raw[:3]):
                    text = str(item.get("text", "")).strip()[:LINKEDIN_BIO_MAX]
                    if not text:
                        continue
                    bios.append(
                        {
                            "id": f"bio-{idx + 1}",
                            "title": _clean_text(item.get("title"), 40) or f"Option {idx + 1}",
                            "badge": _clean_text(item.get("badge"), 24) or "AI Draft",
                            "text": text,
                            "char_count": len(text),
                            "word_count": len(text.split()),
                            "score": score_bio(text, req),
                        }
                    )
                headlines = []
                for idx, item in enumerate(headlines_raw[:3]):
                    text = str(item.get("text", "")).strip()[:LINKEDIN_HEADLINE_MAX]
                    if not text:
                        continue
                    headlines.append(
                        {
                            "id": f"headline-{idx + 1}",
                            "label": _clean_text(item.get("label"), 36) or f"Headline {idx + 1}",
                            "text": text,
                            "char_count": len(text),
                        }
                    )
                if bios and headlines:
                    return {
                        "engine": ai_status["mode"],
                        "engine_label": ai_status["label"],
                        "bios": bios,
                        "headlines": headlines,
                        "limits": {
                            "bio_max": LINKEDIN_BIO_MAX,
                            "headline_max": LINKEDIN_HEADLINE_MAX,
                        },
                        "note": None,
                    }
        except Exception:
            fallback_note = (
                f"{ai_status['label']} was unavailable, so drafts were generated "
                "using the built-in smart engine."
            )

    p = _pronouns(req)
    bios = [_build_single_bio(req, i, p) for i in range(3)]
    headlines = _build_headlines(req)
    return {
        "engine": "builtin",
        "engine_label": "Built-in Smart Engine",
        "bios": bios,
        "headlines": headlines,
        "limits": {
            "bio_max": LINKEDIN_BIO_MAX,
            "headline_max": LINKEDIN_HEADLINE_MAX,
        },
        "note": fallback_note,
    }


def get_presets() -> list[dict[str, Any]]:
    """Curated sample profiles for one-click exploration."""
    return [
        {
            "id": "software-engineer",
            "label": "Software Engineer",
            "data": {
                "name": "Priya Nair",
                "role": "Full-Stack Software Engineer",
                "industry": "FinTech & SaaS",
                "stage": "mid",
                "skills": ["TypeScript", "React", "Python", "PostgreSQL", "System Design", "AWS"],
                "achievements": [
                    "Cut API p95 latency by 48% across core payment endpoints serving 2M+ users",
                    "Led migration of legacy monolith to containerized services with 99.98% uptime",
                    "Mentored 4 junior engineers and established team code-review guidelines",
                ],
                "audience": "recruiters",
                "tone": "professional",
                "format": "balanced",
                "length": "medium",
                "perspective": "first",
                "emoji_level": "subtle",
                "cta_type": "open_to_roles",
                "keywords": ["Microservices", "Distributed Systems"],
                "passion": "Building resilient software that makes complex financial workflows feel effortless",
            },
        },
        {
            "id": "product-manager",
            "label": "Product Manager",
            "data": {
                "name": "Alex Rivera",
                "role": "Senior Product Manager",
                "industry": "B2B SaaS",
                "stage": "senior",
                "skills": ["Product Strategy", "Roadmapping", "User Research", "SQL", "A/B Testing"],
                "achievements": [
                    "Grew self-serve activation rate from 22% to 41% in two quarters",
                    "Launched analytics suite that unlocked $3.4M in expansion ARR",
                    "Aligned engineering, design, and GTM teams across 18 product launches",
                ],
                "audience": "clients",
                "tone": "bold",
                "format": "psv",
                "length": "medium",
                "perspective": "first",
                "emoji_level": "subtle",
                "cta_type": "consulting",
                "keywords": ["PLG", "Enterprise SaaS"],
                "passion": "Turning ambiguous customer pain into products people actually love paying for",
            },
        },
        {
            "id": "data-analyst",
            "label": "Data Analyst",
            "data": {
                "name": "Maya Chen",
                "role": "Data Analyst",
                "industry": "E-Commerce",
                "stage": "early",
                "skills": ["SQL", "Python", "Tableau", "Excel", "Storytelling with Data"],
                "achievements": [
                    "Automated weekly KPI dashboards, saving stakeholders 12+ hours every week",
                    "Identified checkout drop-off pattern that lifted mobile conversion by 6.5%",
                ],
                "audience": "recruiters",
                "tone": "conversational",
                "format": "bullets",
                "length": "medium",
                "perspective": "first",
                "emoji_level": "subtle",
                "cta_type": "open_to_roles",
                "keywords": ["BI", "Cohort Analysis"],
                "passion": "Making numbers clear enough that any team can act on them with confidence",
            },
        },
        {
            "id": "graduate",
            "label": "Recent Graduate",
            "data": {
                "name": "Rohan Kapoor",
                "role": "Junior Cloud & DevOps Engineer",
                "industry": "Cloud Technology",
                "stage": "student",
                "skills": ["Linux", "Docker", "Kubernetes", "GitHub Actions", "Python", "Terraform"],
                "achievements": [
                    "Built an automated CI/CD deployment lab cutting manual deploy time by 70%",
                    "Completed AWS Cloud Practitioner certification and 3 open-source PRs",
                ],
                "audience": "recruiters",
                "tone": "conversational",
                "format": "balanced",
                "length": "short",
                "perspective": "first",
                "emoji_level": "subtle",
                "cta_type": "open_to_roles",
                "keywords": ["CI/CD", "Infrastructure as Code"],
                "passion": "Learning in public and automating away repetitive engineering toil",
            },
        },
        {
            "id": "ux-designer",
            "label": "UX Designer",
            "data": {
                "name": "Sara Jenkins",
                "role": "Lead Product Designer",
                "industry": "HealthTech",
                "stage": "senior",
                "skills": ["Figma", "Design Systems", "Usability Testing", "Accessibility", "Prototyping"],
                "achievements": [
                    "Redesigned patient onboarding, cutting completion time from 9 minutes to 3.5 minutes",
                    "Built a WCAG AA design system adopted by 6 product squads",
                ],
                "audience": "peers",
                "tone": "storytelling",
                "format": "balanced",
                "length": "long",
                "perspective": "first",
                "emoji_level": "none",
                "cta_type": "speaking",
                "keywords": ["UX Research", "Inclusive Design"],
                "passion": "Designing calm, accessible digital experiences for high-stakes everyday moments",
            },
        },
    ]
