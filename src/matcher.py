"""Match resumes to job descriptions, calculate fit scores, and do keyword analysis."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .llm import LLMClient, TokenUsage
from .parser import ParsedResume


@dataclass
class KeywordMatch:
    keyword: str
    found: bool
    category: str  # required, preferred, bonus
    weight: float
    occurrences: int = 0


@dataclass
class MatchResult:
    fit_score: float = 0.0
    keyword_matches: list[KeywordMatch] = field(default_factory=list)
    missing_required: list[str] = field(default_factory=list)
    missing_preferred: list[str] = field(default_factory=list)
    matched_keywords: list[str] = field(default_factory=list)
    keyword_score: float = 0.0
    experience_fit: str = ""
    education_fit: str = ""
    summary: str = ""
    token_usage: TokenUsage = field(default_factory=TokenUsage)

    def to_dict(self) -> dict:
        return {
            "fit_score": round(self.fit_score, 1),
            "keyword_score": round(self.keyword_score, 1),
            "matched_keywords": self.matched_keywords,
            "missing_required": self.missing_required,
            "missing_preferred": self.missing_preferred,
            "experience_fit": self.experience_fit,
            "education_fit": self.education_fit,
            "summary": self.summary,
            "keyword_matches": [
                {"keyword": m.keyword, "found": m.found, "category": m.category,
                 "weight": m.weight, "occurrences": m.occurrences}
                for m in self.keyword_matches
            ],
            "token_usage": self.token_usage.to_dict(),
        }


MATCH_SYSTEM_PROMPT = """You are an expert recruiter and ATS specialist.
Analyze how well a resume matches a job description.

Return JSON with this structure:
{
  "fit_score": <int 0-100>,
  "missing_required_skills": ["skill1", "skill2"],
  "missing_preferred_skills": ["skill1", "skill2"],
  "matched_skills": ["skill1", "skill2"],
  "experience_fit": "<assessment of experience level match>",
  "education_fit": "<assessment of education match>",
  "summary": "<brief overall match assessment>"
}"""


def _extract_keywords_from_jd(jd_text: str) -> list[tuple[str, str, float]]:
    """Extract keywords from a job description with category and weight.

    Returns list of (keyword, category, weight).
    """
    keywords: list[tuple[str, str, float]] = []

    # Common section indicators
    required_indicators = ["required", "must have", "minimum", "essential",
                           "qualifications", "you must", "we require"]
    preferred_indicators = ["preferred", "nice to have", "bonus", "desired",
                            "plus", "advantage", "ideal"]

    lines = jd_text.split("\n")
    current_category = "required"

    for line in lines:
        lower = line.lower().strip()
        if any(ind in lower for ind in required_indicators):
            current_category = "required"
            continue
        if any(ind in lower for ind in preferred_indicators):
            current_category = "preferred"
            continue

        # Extract bullet points as keywords
        bullet_match = re.match(r"^\s*[•\-\*\u2022]\s*(.+)$", line)
        if bullet_match:
            phrase = bullet_match.group(1).strip()
            if 3 < len(phrase) < 80:
                weight = 1.0 if current_category == "required" else 0.5
                keywords.append((phrase, current_category, weight))

        # Also look for comma-separated items on same line
        parts = re.split(r"[,;]\s*", line)
        if len(parts) > 2:
            for part in parts:
                part = part.strip().lstrip("•-*\u2022").strip()
                if 3 < len(part) < 50:
                    weight = 1.0 if current_category == "required" else 0.5
                    keywords.append((part, current_category, weight))

    return keywords


def _count_keyword_occurrences(keyword: str, text: str, case_sensitive: bool = False) -> int:
    """Count how many times a keyword appears in text."""
    if not case_sensitive:
        return len(re.findall(re.escape(keyword.lower()), text.lower()))
    return len(re.findall(re.escape(keyword), text))


def _keyword_matching(resume_text: str, jd_text: str, config: dict) -> tuple[list[KeywordMatch], float]:
    """Perform keyword matching between resume and JD.

    Returns (matches, keyword_score).
    """
    kw_cfg = config.get("keywords", {})
    case_sensitive = kw_cfg.get("case_sensitive", False)
    cat_weights = kw_cfg.get("category_weights", {
        "required_skills": 0.5, "preferred_skills": 0.2,
        "experience_years": 0.2, "education": 0.1,
    })

    jd_keywords = _extract_keywords_from_jd(jd_text)
    matches: list[KeywordMatch] = []

    for keyword, category, weight in jd_keywords:
        occurrences = _count_keyword_occurrences(keyword, resume_text, case_sensitive)
        km = KeywordMatch(
            keyword=keyword,
            found=occurrences > 0,
            category=category,
            weight=weight,
            occurrences=occurrences,
        )
        matches.append(km)

    if not matches:
        return matches, 0.0

    total_weight = sum(m.weight for m in matches)
    matched_weight = sum(m.weight for m in matches if m.found)
    score = (matched_weight / total_weight * 100) if total_weight > 0 else 0.0

    return matches, score


async def match_resume(
    resume_text: str,
    parsed: ParsedResume,
    job_description: str,
    config: dict,
) -> MatchResult:
    """Match a resume against a job description.

    Args:
        resume_text: Raw resume text.
        parsed: Parsed resume data.
        job_description: Job description text.
        config: Application configuration.

    Returns:
        MatchResult with fit scores and keyword analysis.
    """
    # Keyword matching (local)
    matches, kw_score = _keyword_matching(resume_text, job_description, config)

    matched = [m.keyword for m in matches if m.found]
    missing_req = [m.keyword for m in matches if not m.found and m.category == "required"]
    missing_pref = [m.keyword for m in matches if not m.found and m.category == "preferred"]

    # LLM-powered fit analysis
    client = LLMClient(config)
    try:
        user_msg = (
            f"RESUME:\n{resume_text}\n\n"
            f"--- JOB DESCRIPTION ---\n{job_description}\n\n"
            f"KEYWORD MATCH RESULTS:\n"
            f"Matched: {matched}\n"
            f"Missing required: {missing_req}\n"
            f"Missing preferred: {missing_pref}"
        )

        resp = await client.chat_json(
            messages=[{"role": "user", "content": user_msg}],
            system=MATCH_SYSTEM_PROMPT,
        )

        llm_fit = float(resp.get("fit_score", 0))
        # Blend LLM fit score with keyword score
        blended_fit = llm_fit * 0.6 + kw_score * 0.4

        return MatchResult(
            fit_score=blended_fit,
            keyword_matches=matches,
            missing_required=resp.get("missing_required_skills", missing_req),
            missing_preferred=resp.get("missing_preferred_skills", missing_pref),
            matched_keywords=resp.get("matched_skills", matched),
            keyword_score=kw_score,
            experience_fit=resp.get("experience_fit", ""),
            education_fit=resp.get("education_fit", ""),
            summary=resp.get("summary", ""),
            token_usage=client.total_usage,
        )
    finally:
        await client.close()
