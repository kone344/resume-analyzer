"""Suggest resume improvements: missing skills, better wording, formatting."""

from __future__ import annotations

from dataclasses import dataclass, field

from .llm import LLMClient, TokenUsage
from .parser import ParsedResume
from .matcher import MatchResult


@dataclass
class Suggestion:
    category: str  # skills, wording, formatting, content, ats
    priority: str  # high, medium, low
    title: str
    description: str
    specific_changes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "priority": self.priority,
            "title": self.title,
            "description": self.description,
            "specific_changes": self.specific_changes,
        }


@dataclass
class SuggestionResult:
    suggestions: list[Suggestion] = field(default_factory=list)
    missing_skills: list[str] = field(default_factory=list)
    learning_recommendations: list[dict] = field(default_factory=list)
    overall_rating: str = ""
    token_usage: TokenUsage = field(default_factory=TokenUsage)

    def to_dict(self) -> dict:
        return {
            "suggestions": [s.to_dict() for s in self.suggestions],
            "missing_skills": self.missing_skills,
            "learning_recommendations": self.learning_recommendations,
            "overall_rating": self.overall_rating,
            "token_usage": self.token_usage.to_dict(),
        }


SUGGEST_SYSTEM_PROMPT = """You are an expert resume coach and career advisor.
Analyze the resume and provide actionable improvement suggestions.

Return JSON with this structure:
{
  "suggestions": [
    {
      "category": "skills|wording|formatting|content|ats",
      "priority": "high|medium|low",
      "title": "short title",
      "description": "detailed explanation",
      "specific_changes": ["change 1", "change 2"]
    }
  ],
  "missing_skills": ["skill1", "skill2"],
  "learning_recommendations": [
    {"skill": "skill name", "resources": ["resource1"], "time_estimate": "2-4 weeks"}
  ],
  "overall_rating": "brief overall assessment"
}"""


async def suggest_improvements(
    resume_text: str,
    parsed: ParsedResume,
    config: dict,
    job_description: str | None = None,
    match_result: MatchResult | None = None,
) -> SuggestionResult:
    """Generate improvement suggestions for a resume.

    Args:
        resume_text: Raw resume text.
        parsed: Parsed resume data.
        config: Application configuration.
        job_description: Optional job description for targeted suggestions.
        match_result: Optional pre-computed match result.

    Returns:
        SuggestionResult with categorized suggestions.
    """
    client = LLMClient(config)
    try:
        user_msg = f"RESUME:\n{resume_text}\n\n"
        user_msg += f"PARSED SECTIONS: {parsed.sections_found}\n"
        user_msg += f"SKILLS FOUND: {parsed.skills}\n"
        user_msg += f"EXPERIENCE ENTRIES: {len(parsed.experience)}\n"
        user_msg += f"EDUCATION ENTRIES: {len(parsed.education)}\n\n"

        if job_description:
            user_msg += f"TARGET JOB DESCRIPTION:\n{job_description}\n\n"

        if match_result:
            user_msg += (
                f"MATCH RESULTS:\n"
                f"Fit score: {match_result.fit_score:.1f}\n"
                f"Missing required: {match_result.missing_required}\n"
                f"Missing preferred: {match_result.missing_preferred}\n"
                f"Matched keywords: {match_result.matched_keywords}\n\n"
            )

        user_msg += "Provide detailed, actionable suggestions for improvement."

        resp = await client.chat_json(
            messages=[{"role": "user", "content": user_msg}],
            system=SUGGEST_SYSTEM_PROMPT,
        )

        suggestions = []
        for s in resp.get("suggestions", []):
            suggestions.append(Suggestion(
                category=s.get("category", "content"),
                priority=s.get("priority", "medium"),
                title=s.get("title", ""),
                description=s.get("description", ""),
                specific_changes=s.get("specific_changes", []),
            ))

        return SuggestionResult(
            suggestions=suggestions,
            missing_skills=resp.get("missing_skills", []),
            learning_recommendations=resp.get("learning_recommendations", []),
            overall_rating=resp.get("overall_rating", ""),
            token_usage=client.total_usage,
        )
    finally:
        await client.close()
