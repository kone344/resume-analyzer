"""Generate analysis reports in Markdown, HTML, and JSON formats."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .scorer import ScoreResult
from .matcher import MatchResult
from .suggester import SuggestionResult
from .analyzer import AnalysisResult


def generate_markdown_report(
    resume_name: str,
    score: ScoreResult | None = None,
    match: MatchResult | None = None,
    suggestions: SuggestionResult | None = None,
    analysis: AnalysisResult | None = None,
) -> str:
    """Generate a Markdown report from analysis results."""
    lines: list[str] = []
    lines.append(f"# Resume Analysis Report")
    lines.append(f"")
    lines.append(f"**Resume:** {resume_name}")
    lines.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append("")

    # Scoring section
    if score:
        lines.append("## Scoring Results")
        lines.append("")
        lines.append(f"| Dimension | Score |")
        lines.append(f"|-----------|-------|")
        lines.append(f"| Relevance | {score.relevance:.0f}/100 |")
        lines.append(f"| Completeness | {score.completeness:.0f}/100 |")
        lines.append(f"| Clarity | {score.clarity:.0f}/100 |")
        lines.append(f"| **Composite** | **{score.composite:.0f}/100** |")
        lines.append(f"| ATS Compatibility | {score.ats_score:.0f}/100 |")
        lines.append("")

        if score.details.get("feedback"):
            lines.append(f"**Feedback:** {score.details['feedback']}")
            lines.append("")

        if score.details.get("strengths"):
            lines.append("**Strengths:**")
            for s in score.details["strengths"]:
                lines.append(f"- {s}")
            lines.append("")

        if score.details.get("weaknesses"):
            lines.append("**Weaknesses:**")
            for w in score.details["weaknesses"]:
                lines.append(f"- {w}")
            lines.append("")

    # Match section
    if match:
        lines.append("## Job Match Results")
        lines.append("")
        lines.append(f"- **Fit Score:** {match.fit_score:.0f}/100")
        lines.append(f"- **Keyword Score:** {match.keyword_score:.0f}/100")
        lines.append("")

        if match.matched_keywords:
            lines.append("**Matched Keywords:**")
            for kw in match.matched_keywords:
                lines.append(f"- {kw}")
            lines.append("")

        if match.missing_required:
            lines.append("**Missing Required Skills:**")
            for kw in match.missing_required:
                lines.append(f"- {kw}")
            lines.append("")

        if match.missing_preferred:
            lines.append("**Missing Preferred Skills:**")
            for kw in match.missing_preferred:
                lines.append(f"- {kw}")
            lines.append("")

        if match.experience_fit:
            lines.append(f"**Experience Fit:** {match.experience_fit}")
            lines.append("")

        if match.summary:
            lines.append(f"**Summary:** {match.summary}")
            lines.append("")

    # Analysis section
    if analysis:
        lines.append("## Deep Analysis")
        lines.append("")

        ct = analysis.career_trajectory
        lines.append("### Career Trajectory")
        lines.append(f"- **Direction:** {ct.direction}")
        lines.append(f"- **Years of Experience:** {ct.years_experience:.1f}")
        lines.append(f"- **Roles Count:** {ct.roles_count}")
        if ct.industries:
            lines.append(f"- **Industries:** {', '.join(ct.industries)}")
        if ct.progression_summary:
            lines.append(f"- **Progression:** {ct.progression_summary}")
        lines.append("")

        if analysis.strengths:
            lines.append("### Strengths")
            for s in analysis.strengths:
                lines.append(f"- {s}")
            lines.append("")

        if analysis.weaknesses:
            lines.append("### Weaknesses")
            for w in analysis.weaknesses:
                lines.append(f"- {w}")
            lines.append("")

        if analysis.skill_gaps:
            lines.append("### Skill Gaps")
            for gap in analysis.skill_gaps:
                lines.append(f"- **{gap.skill}** ({gap.importance}): {gap.current_level} -> {gap.target_level}")
                if gap.learning_path:
                    lines.append(f"  - Learning path: {' -> '.join(gap.learning_path)}")
                if gap.estimated_time:
                    lines.append(f"  - Estimated time: {gap.estimated_time}")
            lines.append("")

        if analysis.industry_fit:
            lines.append("### Industry Fit")
            for ind in analysis.industry_fit:
                lines.append(f"- {ind}")
            lines.append("")

        if analysis.salary_estimate:
            lines.append(f"**Salary Estimate:** {analysis.salary_estimate}")
            lines.append("")

        if analysis.overall_assessment:
            lines.append(f"### Overall Assessment")
            lines.append(analysis.overall_assessment)
            lines.append("")

    # Suggestions section
    if suggestions:
        lines.append("## Improvement Suggestions")
        lines.append("")

        if suggestions.overall_rating:
            lines.append(f"**Overall Rating:** {suggestions.overall_rating}")
            lines.append("")

        # Group by priority
        for priority in ["high", "medium", "low"]:
            priority_suggestions = [s for s in suggestions.suggestions if s.priority == priority]
            if priority_suggestions:
                lines.append(f"### {priority.title()} Priority")
                for s in priority_suggestions:
                    lines.append(f"**[{s.category.upper()}] {s.title}**")
                    lines.append(f"{s.description}")
                    if s.specific_changes:
                        for change in s.specific_changes:
                            lines.append(f"- {change}")
                    lines.append("")

        if suggestions.learning_recommendations:
            lines.append("### Learning Recommendations")
            for rec in suggestions.learning_recommendations:
                skill = rec.get("skill", "")
                resources = rec.get("resources", [])
                time_est = rec.get("time_estimate", "")
                lines.append(f"- **{skill}** ({time_est})")
                for r in resources:
                    lines.append(f"  - {r}")
            lines.append("")

    # Token usage summary
    total_tokens = 0
    if score:
        total_tokens += score.token_usage.total_tokens
    if match:
        total_tokens += match.token_usage.total_tokens
    if suggestions:
        total_tokens += suggestions.token_usage.total_tokens
    if analysis:
        total_tokens += analysis.token_usage.total_tokens

    if total_tokens > 0:
        lines.append("---")
        lines.append(f"*Total LLM tokens used: {total_tokens}*")

    return "\n".join(lines)


def generate_html_report(markdown_content: str) -> str:
    """Convert markdown report to basic HTML."""
    # Simple markdown-to-HTML conversion
    html_lines = []
    html_lines.append("<!DOCTYPE html>")
    html_lines.append("<html><head>")
    html_lines.append("<meta charset='utf-8'>")
    html_lines.append("<title>Resume Analysis Report</title>")
    html_lines.append("<style>")
    html_lines.append("body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; max-width: 900px; margin: 0 auto; padding: 20px; line-height: 1.6; }")
    html_lines.append("h1 { border-bottom: 2px solid #333; padding-bottom: 10px; }")
    html_lines.append("h2 { color: #2c5282; border-bottom: 1px solid #e2e8f0; }")
    html_lines.append("h3 { color: #2d3748; }")
    html_lines.append("table { border-collapse: collapse; width: 100%; margin: 1em 0; }")
    html_lines.append("th, td { border: 1px solid #e2e8f0; padding: 8px 12px; text-align: left; }")
    html_lines.append("th { background: #edf2f7; }")
    html_lines.append("li { margin: 4px 0; }")
    html_lines.append("</style>")
    html_lines.append("</head><body>")

    in_table = False
    table_header_done = False

    for line in markdown_content.split("\n"):
        if line.startswith("# "):
            html_lines.append(f"<h1>{line[2:]}</h1>")
        elif line.startswith("## "):
            html_lines.append(f"<h2>{line[3:]}</h2>")
        elif line.startswith("### "):
            html_lines.append(f"<h3>{line[4:]}</h3>")
        elif line.startswith("|") and "|" in line[1:]:
            cells = [c.strip() for c in line.split("|")[1:-1]]
            if all(set(c) <= set("- ") for c in cells):
                continue  # skip separator
            if not in_table:
                html_lines.append("<table>")
                in_table = True
                table_header_done = False
            if not table_header_done:
                html_lines.append("<tr>" + "".join(f"<th>{c}</th>" for c in cells) + "</tr>")
                table_header_done = True
            else:
                html_lines.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
        elif line.startswith("- "):
            if in_table:
                html_lines.append("</table>")
                in_table = False
                table_header_done = False
            content = line[2:]
            content = content.replace("**", "<strong>").replace("**", "</strong>")
            content = content.replace("*", "<em>").replace("*", "</em>")
            html_lines.append(f"<li>{content}</li>")
        elif line.strip() == "":
            if in_table:
                html_lines.append("</table>")
                in_table = False
                table_header_done = False
            html_lines.append("")
        else:
            if in_table:
                html_lines.append("</table>")
                in_table = False
                table_header_done = False
            line = line.replace("**", "<strong>").replace("**", "</strong>")
            line = line.replace("*", "<em>").replace("*", "</em>")
            html_lines.append(f"<p>{line}</p>")

    if in_table:
        html_lines.append("</table>")

    html_lines.append("</body></html>")
    return "\n".join(html_lines)


def generate_json_report(
    resume_name: str,
    score: ScoreResult | None = None,
    match: MatchResult | None = None,
    suggestions: SuggestionResult | None = None,
    analysis: AnalysisResult | None = None,
) -> str:
    """Generate a JSON report from analysis results."""
    data: dict = {
        "resume": resume_name,
        "generated_at": datetime.now().isoformat(),
    }
    if score:
        data["scoring"] = score.to_dict()
    if match:
        data["matching"] = match.to_dict()
    if suggestions:
        data["suggestions"] = suggestions.to_dict()
    if analysis:
        data["analysis"] = analysis.to_dict()
    return json.dumps(data, indent=2, ensure_ascii=False)


def save_report(
    content: str,
    output_dir: str | Path,
    filename: str,
    fmt: str = "markdown",
) -> Path:
    """Save a report to disk.

    Args:
        content: Report content.
        output_dir: Directory to save in.
        filename: Base filename (without extension).
        fmt: Report format (markdown, html, json).

    Returns:
        Path to saved file.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    ext_map = {"markdown": ".md", "html": ".html", "json": ".json"}
    ext = ext_map.get(fmt, ".txt")
    filepath = out / f"{filename}{ext}"
    filepath.write_text(content, encoding="utf-8")
    return filepath
