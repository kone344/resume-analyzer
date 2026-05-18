"""LLM-powered resume scoring: relevance, completeness, clarity (0-100)."""

from __future__ import annotations

from dataclasses import dataclass, field

from .llm import LLMClient, TokenUsage
from .parser import ParsedResume


@dataclass
class ScoreResult:
    relevance: float = 0.0
    completeness: float = 0.0
    clarity: float = 0.0
    composite: float = 0.0
    ats_score: float = 0.0
    details: dict = field(default_factory=dict)
    token_usage: TokenUsage = field(default_factory=TokenUsage)

    def to_dict(self) -> dict:
        return {
            "relevance": round(self.relevance, 1),
            "completeness": round(self.completeness, 1),
            "clarity": round(self.clarity, 1),
            "composite": round(self.composite, 1),
            "ats_score": round(self.ats_score, 1),
            "details": self.details,
            "token_usage": self.token_usage.to_dict(),
        }


# ATS compatibility scoring keywords / section checks
ATS_REQUIRED_SECTIONS = ["contact_info", "experience", "education", "skills"]
ATS_PENALTIES = {"tables": -10, "images": -5, "headers_footers": -3, "columns": -8}


def _calculate_ats_score(parsed: ParsedResume, config: dict) -> float:
    """Calculate ATS compatibility score based on parsed resume structure."""
    ats_cfg = config.get("ats", {})
    score = 100.0

    required = ats_cfg.get("required_sections", ATS_REQUIRED_SECTIONS)
    found = set(parsed.sections_found)
    section_map = {
        "contact_info": bool(parsed.contact.email or parsed.contact.phone),
        "experience": bool(parsed.experience),
        "education": bool(parsed.education),
        "skills": bool(parsed.skills),
    }

    for sec in required:
        if not section_map.get(sec, False):
            score -= 15.0

    # Formatting checks on raw text
    text = parsed.raw_text
    penalties = ats_cfg.get("format_penalties", ATS_PENALTIES)

    # Check for table-like structures (multiple tabs or pipe characters in lines)
    table_lines = [l for l in text.split("\n") if l.count("\t") >= 2 or l.count("|") >= 3]
    if len(table_lines) > 3:
        score += penalties.get("tables", -10)

    # Check for common problematic patterns
    if "[image" in text.lower() or "![alt" in text.lower():
        score += penalties.get("images", -5)

    return max(0.0, min(100.0, score))


def _compute_composite(relevance: float, completeness: float, clarity: float,
                       config: dict) -> float:
    """Weighted composite score."""
    weights = config.get("scoring", {}).get("weights", {})
    w_rel = weights.get("relevance", 0.4)
    w_comp = weights.get("completeness", 0.3)
    w_clar = weights.get("clarity", 0.3)
    return relevance * w_rel + completeness * w_comp + clarity * w_clar


SCORE_SYSTEM_PROMPT = """You are an expert resume reviewer and career coach.
Analyze the resume provided and score it on three dimensions, each on a 0-100 integer scale:
- relevance: How relevant and well-targeted the resume is for typical industry roles
- completeness: Whether all essential sections (contact, summary, experience, education, skills) are present and well-developed
- clarity: How clear, well-organized, and easy to read the resume is (structure, formatting, bullet quality)

Return your response as JSON with this exact structure:
{
  "relevance": <int 0-100>,
  "completeness": <int 0-100>,
  "clarity": <int 0-100>,
  "feedback": "<brief overall assessment>",
  "strengths": ["<strength 1>", "<strength 2>"],
  "weaknesses": ["<weakness 1>", "<weakness 2>"]
}"""


async def score_resume(
    resume_text: str,
    parsed: ParsedResume,
    config: dict,
    job_description: str | None = None,
) -> ScoreResult:
    """Score a resume using LLM analysis plus ATS checks.

    Args:
        resume_text: Raw resume text.
        parsed: Pre-parsed resume data.
        config: Application configuration.
        job_description: Optional JD for relevance scoring.

    Returns:
        ScoreResult with individual and composite scores.
    """
    client = LLMClient(config)

    try:
        user_msg = f"Please analyze and score this resume:\n\n{resume_text}"
        if job_description:
            user_msg += f"\n\n--- JOB DESCRIPTION ---\n{job_description}\n\nScore relevance against this specific job description."

        resp = await client.chat_json(
            messages=[{"role": "user", "content": user_msg}],
            system=SCORE_SYSTEM_PROMPT,
        )

        relevance = float(resp.get("relevance", 0))
        completeness = float(resp.get("completeness", 0))
        clarity = float(resp.get("clarity", 0))

        ats = _calculate_ats_score(parsed, config)
        composite = _compute_composite(relevance, completeness, clarity, config)

        result = ScoreResult(
            relevance=relevance,
            completeness=completeness,
            clarity=clarity,
            composite=composite,
            ats_score=ats,
            details={
                "feedback": resp.get("feedback", ""),
                "strengths": resp.get("strengths", []),
                "weaknesses": resp.get("weaknesses", []),
            },
            token_usage=client.total_usage,
        )
        return result
    finally:
        await client.close()
