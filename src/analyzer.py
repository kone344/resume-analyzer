"""Deep resume analysis: career trajectory, skill gaps, strengths/weaknesses."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .llm import LLMClient, TokenUsage
from .parser import ParsedResume


@dataclass
class CareerTrajectory:
    direction: str = ""  # ascending, lateral, transitional, unclear
    progression_summary: str = ""
    years_experience: float = 0.0
    roles_count: int = 0
    industries: list[str] = field(default_factory=list)


@dataclass
class SkillGap:
    skill: str
    importance: str  # critical, important, nice-to-have
    current_level: str  # none, beginner, intermediate, advanced
    target_level: str
    learning_path: list[str] = field(default_factory=list)
    estimated_time: str = ""


@dataclass
class AnalysisResult:
    career_trajectory: CareerTrajectory = field(default_factory=CareerTrajectory)
    strengths: list[str] = field(default_factory=list)
    weaknesses: list[str] = field(default_factory=list)
    skill_gaps: list[SkillGap] = field(default_factory=list)
    industry_fit: list[str] = field(default_factory=list)
    salary_estimate: str = ""
    ats_issues: list[str] = field(default_factory=list)
    formatting_issues: list[str] = field(default_factory=list)
    overall_assessment: str = ""
    token_usage: TokenUsage = field(default_factory=TokenUsage)
    analyzed_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> dict:
        return {
            "career_trajectory": {
                "direction": self.career_trajectory.direction,
                "progression_summary": self.career_trajectory.progression_summary,
                "years_experience": self.career_trajectory.years_experience,
                "roles_count": self.career_trajectory.roles_count,
                "industries": self.career_trajectory.industries,
            },
            "strengths": self.strengths,
            "weaknesses": self.weaknesses,
            "skill_gaps": [
                {"skill": sg.skill, "importance": sg.importance,
                 "current_level": sg.current_level, "target_level": sg.target_level,
                 "learning_path": sg.learning_path, "estimated_time": sg.estimated_time}
                for sg in self.skill_gaps
            ],
            "industry_fit": self.industry_fit,
            "salary_estimate": self.salary_estimate,
            "ats_issues": self.ats_issues,
            "formatting_issues": self.formatting_issues,
            "overall_assessment": self.overall_assessment,
            "token_usage": self.token_usage.to_dict(),
            "analyzed_at": self.analyzed_at,
        }


ANALYSIS_SYSTEM_PROMPT = """You are a senior career strategist and resume analyst.
Perform a deep analysis of the resume covering career trajectory, skill gaps, strengths,
weaknesses, and industry fit.

Return JSON with this structure:
{
  "career_trajectory": {
    "direction": "ascending|lateral|transitional|unclear",
    "progression_summary": "description of career progression",
    "years_experience": <float>,
    "roles_count": <int>,
    "industries": ["industry1", "industry2"]
  },
  "strengths": ["strength 1", "strength 2"],
  "weaknesses": ["weakness 1", "weakness 2"],
  "skill_gaps": [
    {
      "skill": "skill name",
      "importance": "critical|important|nice-to-have",
      "current_level": "none|beginner|intermediate|advanced",
      "target_level": "intermediate|advanced|expert",
      "learning_path": ["step 1", "step 2"],
      "estimated_time": "time estimate"
    }
  ],
  "industry_fit": ["suitable industry 1", "suitable industry 2"],
  "salary_estimate": "salary range estimate based on experience and skills",
  "ats_issues": ["issue 1", "issue 2"],
  "formatting_issues": ["issue 1", "issue 2"],
  "overall_assessment": "comprehensive overall assessment"
}"""


async def analyze_resume(
    resume_text: str,
    parsed: ParsedResume,
    config: dict,
    job_description: str | None = None,
) -> AnalysisResult:
    """Perform deep analysis of a resume.

    Args:
        resume_text: Raw resume text.
        parsed: Parsed resume data.
        config: Application configuration.
        job_description: Optional JD for targeted analysis.

    Returns:
        AnalysisResult with career trajectory, skill gaps, etc.
    """
    client = LLMClient(config)
    try:
        user_msg = f"RESUME TEXT:\n{resume_text}\n\n"
        user_msg += f"STRUCTURED DATA:\n"
        user_msg += f"Contact: {parsed.contact.name}, {parsed.contact.email}\n"
        user_msg += f"Experience entries: {len(parsed.experience)}\n"
        for exp in parsed.experience:
            user_msg += f"  - {exp.title} at {exp.company} ({exp.dates})\n"
        user_msg += f"Education entries: {len(parsed.education)}\n"
        for edu in parsed.education:
            user_msg += f"  - {edu.degree} from {edu.institution} ({edu.dates})\n"
        user_msg += f"Skills: {parsed.skills}\n"
        user_msg += f"Certifications: {parsed.certifications}\n\n"

        if job_description:
            user_msg += f"TARGET JOB DESCRIPTION:\n{job_description}\n\n"

        user_msg += "Perform a deep career analysis."

        resp = await client.chat_json(
            messages=[{"role": "user", "content": user_msg}],
            system=ANALYSIS_SYSTEM_PROMPT,
        )

        ct_raw = resp.get("career_trajectory", {})
        trajectory = CareerTrajectory(
            direction=ct_raw.get("direction", ""),
            progression_summary=ct_raw.get("progression_summary", ""),
            years_experience=float(ct_raw.get("years_experience", 0)),
            roles_count=int(ct_raw.get("roles_count", 0)),
            industries=ct_raw.get("industries", []),
        )

        gaps = []
        for sg in resp.get("skill_gaps", []):
            gaps.append(SkillGap(
                skill=sg.get("skill", ""),
                importance=sg.get("importance", ""),
                current_level=sg.get("current_level", ""),
                target_level=sg.get("target_level", ""),
                learning_path=sg.get("learning_path", []),
                estimated_time=sg.get("estimated_time", ""),
            ))

        return AnalysisResult(
            career_trajectory=trajectory,
            strengths=resp.get("strengths", []),
            weaknesses=resp.get("weaknesses", []),
            skill_gaps=gaps,
            industry_fit=resp.get("industry_fit", []),
            salary_estimate=resp.get("salary_estimate", ""),
            ats_issues=resp.get("ats_issues", []),
            formatting_issues=resp.get("formatting_issues", []),
            overall_assessment=resp.get("overall_assessment", ""),
            token_usage=client.total_usage,
        )
    finally:
        await client.close()


async def compare_resumes(
    resume_text_a: str,
    parsed_a: ParsedResume,
    resume_text_b: str,
    parsed_b: ParsedResume,
    config: dict,
    job_description: str | None = None,
) -> dict:
    """Side-by-side comparison of two resumes.

    Returns a dict with comparison data.
    """
    client = LLMClient(config)
    try:
        user_msg = (
            f"RESUME A:\n{resume_text_a}\n\n"
            f"RESUME B:\n{resume_text_b}\n\n"
        )
        if job_description:
            user_msg += f"JOB DESCRIPTION:\n{job_description}\n\n"

        user_msg += (
            "Compare these two resumes side by side. Return JSON:\n"
            "{\n"
            '  "winner": "A|B|tie",\n'
            '  "summary": "brief comparison summary",\n'
            '  "dimensions": {\n'
            '    "experience": {"winner": "A|B|tie", "explanation": "..."},\n'
            '    "skills": {"winner": "A|B|tie", "explanation": "..."},\n'
            '    "education": {"winner": "A|B|tie", "explanation": "..."},\n'
            '    "presentation": {"winner": "A|B|tie", "explanation": "..."}\n'
            "  },\n"
            '  "recommendation": "which candidate to prioritize and why"\n'
            "}"
        )

        resp = await client.chat_json(messages=[{"role": "user", "content": user_msg}])
        resp["token_usage"] = client.total_usage.to_dict()
        return resp
    finally:
        await client.close()
