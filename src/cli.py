"""CLI interface for Resume Analyzer with subcommands: analyze, score, match, suggest, history."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.markdown import Markdown

from .config import get_config
from .loader import load_resume
from .parser import parse_resume
from .scorer import score_resume
from .matcher import match_resume
from .suggester import suggest_improvements
from .analyzer import analyze_resume, compare_resumes
from .report import (
    generate_markdown_report, generate_html_report, generate_json_report,
    save_report,
)
from .database import save_analysis, save_comparison, get_history, get_comparison_history

console = Console()


def _get_resume_text(resume_path: str) -> str:
    """Load and validate a resume file."""
    text = load_resume(resume_path)
    if not text.strip():
        console.print("[red]Error: Resume file is empty.[/red]")
        sys.exit(1)
    return text


def _get_job_description(job: str | None) -> str | None:
    """Load job description from file or return as-is."""
    if not job:
        return None
    p = Path(job)
    if p.is_file():
        return p.read_text(encoding="utf-8")
    return job


def _format_score_bar(score: float, width: int = 20) -> str:
    """Create a text-based progress bar."""
    filled = int(score / 100 * width)
    bar = "#" * filled + "-" * (width - filled)
    if score >= 90:
        color = "green"
    elif score >= 75:
        color = "yellow"
    elif score >= 60:
        color = "orange3"
    else:
        color = "red"
    return f"[{color}][{bar}] {score:.0f}/100[/{color}]"


@click.group()
@click.version_option(version="1.0.0")
def main():
    """Resume Analyzer - LLM-powered resume analysis and scoring tool."""
    pass


@main.command()
@click.argument("resume_path")
@click.option("--job", "-j", default=None, help="Job description text or file path")
@click.option("--output", "-o", default=None, help="Output report file path")
@click.option("--format", "-f", "fmt", default="markdown",
              type=click.Choice(["markdown", "html", "json"]), help="Report format")
@click.option("--save/--no-save", default=True, help="Save to history database")
def analyze(resume_path: str, job: str | None, output: str | None,
            fmt: str, save: bool):
    """Analyze a resume: score, match, suggest improvements, deep analysis."""
    asyncio.run(_analyze(resume_path, job, output, fmt, save))


async def _analyze(resume_path: str, job: str | None, output: str | None,
                   fmt: str, save: bool):
    config = get_config()
    console.print(f"\n[bold blue]Loading resume:[/bold blue] {resume_path}")
    resume_text = _get_resume_text(resume_path)
    parsed = parse_resume(resume_text)
    jd_text = _get_job_description(job)

    console.print("[bold blue]Running full analysis...[/bold blue]\n")

    # Score
    with console.status("Scoring resume..."):
        score_result = await score_resume(resume_text, parsed, config, jd_text)
    console.print("[green]Scoring complete[/green]")

    # Match (if JD provided)
    match_result = None
    if jd_text:
        with console.status("Matching against job description..."):
            match_result = await match_resume(resume_text, parsed, jd_text, config)
        console.print("[green]Matching complete[/green]")

    # Suggestions
    with console.status("Generating suggestions..."):
        suggest_result = await suggest_improvements(
            resume_text, parsed, config, jd_text, match_result
        )
    console.print("[green]Suggestions complete[/green]")

    # Deep analysis
    with console.status("Performing deep analysis..."):
        analysis_result = await analyze_resume(resume_text, parsed, config, jd_text)
    console.print("[green]Analysis complete[/green]\n")

    # Display results
    _display_score(score_result)
    if match_result:
        _display_match(match_result)
    _display_suggestions(suggest_result)
    _display_analysis(analysis_result)

    # Generate report
    md_report = generate_markdown_report(
        Path(resume_path).name, score_result, match_result,
        suggest_result, analysis_result,
    )

    if fmt == "html":
        content = generate_html_report(md_report)
    elif fmt == "json":
        content = generate_json_report(
            Path(resume_path).name, score_result, match_result,
            suggest_result, analysis_result,
        )
    else:
        content = md_report

    if output:
        out_path = save_report(content, Path(output).parent, Path(output).stem, fmt)
        console.print(f"\n[green]Report saved to: {out_path}[/green]")
    else:
        reports_dir = config.get("reports", {}).get("output_dir", "reports")
        filename = f"analysis_{Path(resume_path).stem}"
        out_path = save_report(content, reports_dir, filename, fmt)
        console.print(f"\n[green]Report saved to: {out_path}[/green]")

    # Save to database
    if save:
        total_tokens = (
            score_result.token_usage.total_tokens
            + (match_result.token_usage.total_tokens if match_result else 0)
            + suggest_result.token_usage.total_tokens
            + analysis_result.token_usage.total_tokens
        )
        record_id = save_analysis(
            resume_name=Path(resume_path).name,
            resume_text=resume_text,
            job_description=jd_text,
            score_result=score_result.to_dict(),
            match_result=match_result.to_dict() if match_result else None,
            suggestions_result=suggest_result.to_dict(),
            analysis_result=analysis_result.to_dict(),
            tokens_used=total_tokens,
            config=config,
        )
        console.print(f"[dim]Saved to history (ID: {record_id})[/dim]")


@main.command()
@click.argument("resume_path")
@click.option("--job", "-j", default=None, help="Job description text or file path")
def score(resume_path: str, job: str | None):
    """Score a resume on relevance, completeness, and clarity."""
    asyncio.run(_score(resume_path, job))


async def _score(resume_path: str, job: str | None):
    config = get_config()
    resume_text = _get_resume_text(resume_path)
    parsed = parse_resume(resume_text)
    jd_text = _get_job_description(job)

    with console.status("Scoring resume..."):
        result = await score_resume(resume_text, parsed, config, jd_text)

    _display_score(result)


def _display_score(result):
    """Display scoring results in a rich table."""
    console.print("\n[bold]Resume Scoring Results[/bold]")
    table = Table(show_header=True, header_style="bold")
    table.add_column("Dimension", width=20)
    table.add_column("Score", width=30)
    table.add_row("Relevance", _format_score_bar(result.relevance))
    table.add_row("Completeness", _format_score_bar(result.completeness))
    table.add_row("Clarity", _format_score_bar(result.clarity))
    table.add_row("[bold]Composite[/bold]", _format_score_bar(result.composite))
    table.add_row("ATS Compatibility", _format_score_bar(result.ats_score))
    console.print(table)

    if result.details.get("feedback"):
        console.print(Panel(result.details["feedback"], title="Feedback", border_style="blue"))

    if result.details.get("strengths"):
        console.print("\n[green]Strengths:[/green]")
        for s in result.details["strengths"]:
            console.print(f"  + {s}")

    if result.details.get("weaknesses"):
        console.print("\n[red]Weaknesses:[/red]")
        for w in result.details["weaknesses"]:
            console.print(f"  - {w}")

    console.print(f"\n[dim]Tokens used: {result.token_usage.total_tokens}[/dim]")


@main.command()
@click.argument("resume_path")
@click.argument("job_description")
def match(resume_path: str, job_description: str):
    """Match a resume against a job description."""
    asyncio.run(_match(resume_path, job_description))


async def _match(resume_path: str, job_description: str):
    config = get_config()
    resume_text = _get_resume_text(resume_path)
    parsed = parse_resume(resume_text)
    jd_text = _get_job_description(job_description)

    with console.status("Matching resume to job description..."):
        result = await match_resume(resume_text, parsed, jd_text, config)

    _display_match(result)


def _display_match(result):
    """Display match results."""
    console.print("\n[bold]Job Match Results[/bold]")
    console.print(f"  Fit Score: {_format_score_bar(result.fit_score)}")
    console.print(f"  Keyword Score: {_format_score_bar(result.keyword_score)}")

    if result.matched_keywords:
        console.print(f"\n[green]Matched Keywords ({len(result.matched_keywords)}):[/green]")
        for kw in result.matched_keywords[:20]:
            console.print(f"  [green]+[/green] {kw}")

    if result.missing_required:
        console.print(f"\n[red]Missing Required ({len(result.missing_required)}):[/red]")
        for kw in result.missing_required:
            console.print(f"  [red]-[/red] {kw}")

    if result.missing_preferred:
        console.print(f"\n[yellow]Missing Preferred ({len(result.missing_preferred)}):[/yellow]")
        for kw in result.missing_preferred:
            console.print(f"  [yellow]-[/yellow] {kw}")

    if result.experience_fit:
        console.print(f"\n[bold]Experience Fit:[/bold] {result.experience_fit}")
    if result.summary:
        console.print(f"\n[bold]Summary:[/bold] {result.summary}")

    console.print(f"\n[dim]Tokens used: {result.token_usage.total_tokens}[/dim]")


@main.command()
@click.argument("resume_path")
@click.option("--job", "-j", default=None, help="Job description text or file path")
def suggest(resume_path: str, job: str | None):
    """Suggest improvements for a resume."""
    asyncio.run(_suggest(resume_path, job))


async def _suggest(resume_path: str, job: str | None):
    config = get_config()
    resume_text = _get_resume_text(resume_path)
    parsed = parse_resume(resume_text)
    jd_text = _get_job_description(job)

    with console.status("Generating improvement suggestions..."):
        result = await suggest_improvements(resume_text, parsed, config, jd_text)

    _display_suggestions(result)


def _display_suggestions(result):
    """Display suggestions."""
    console.print("\n[bold]Improvement Suggestions[/bold]")

    if result.overall_rating:
        console.print(Panel(result.overall_rating, title="Overall Rating", border_style="blue"))

    for priority in ["high", "medium", "low"]:
        items = [s for s in result.suggestions if s.priority == priority]
        if not items:
            continue
        color = {"high": "red", "medium": "yellow", "low": "cyan"}[priority]
        console.print(f"\n[{color}]{priority.upper()} PRIORITY[/{color}]")
        for s in items:
            console.print(f"\n  [bold][{s.category.upper()}] {s.title}[/bold]")
            console.print(f"  {s.description}")
            for change in s.specific_changes:
                console.print(f"    -> {change}")

    if result.learning_recommendations:
        console.print("\n[bold cyan]Learning Recommendations:[/bold cyan]")
        for rec in result.learning_recommendations:
            skill = rec.get("skill", "")
            time_est = rec.get("time_estimate", "")
            console.print(f"  [bold]{skill}[/bold] ({time_est})")
            for r in rec.get("resources", []):
                console.print(f"    - {r}")

    console.print(f"\n[dim]Tokens used: {result.token_usage.total_tokens}[/dim]")


@main.command()
@click.argument("resume_path")
@click.option("--job", "-j", default=None, help="Job description text or file path")
def deep(resume_path: str, job: str | None):
    """Deep analysis: career trajectory, skill gaps, strengths/weaknesses."""
    asyncio.run(_deep(resume_path, job))


async def _deep(resume_path: str, job: str | None):
    config = get_config()
    resume_text = _get_resume_text(resume_path)
    parsed = parse_resume(resume_text)
    jd_text = _get_job_description(job)

    with console.status("Performing deep analysis..."):
        result = await analyze_resume(resume_text, parsed, config, jd_text)

    _display_analysis(result)


def _display_analysis(result):
    """Display deep analysis results."""
    console.print("\n[bold]Deep Analysis Results[/bold]")

    ct = result.career_trajectory
    console.print(f"\n[bold]Career Trajectory[/bold]")
    console.print(f"  Direction: {ct.direction}")
    console.print(f"  Years of Experience: {ct.years_experience:.1f}")
    console.print(f"  Roles Count: {ct.roles_count}")
    if ct.industries:
        console.print(f"  Industries: {', '.join(ct.industries)}")
    if ct.progression_summary:
        console.print(f"  Progression: {ct.progression_summary}")

    if result.strengths:
        console.print(f"\n[green]Strengths:[/green]")
        for s in result.strengths:
            console.print(f"  + {s}")

    if result.weaknesses:
        console.print(f"\n[red]Weaknesses:[/red]")
        for w in result.weaknesses:
            console.print(f"  - {w}")

    if result.skill_gaps:
        console.print(f"\n[bold]Skill Gaps:[/bold]")
        gap_table = Table(show_header=True, header_style="bold")
        gap_table.add_column("Skill")
        gap_table.add_column("Importance")
        gap_table.add_column("Current")
        gap_table.add_column("Target")
        gap_table.add_column("Est. Time")
        for gap in result.skill_gaps:
            gap_table.add_row(
                gap.skill, gap.importance, gap.current_level,
                gap.target_level, gap.estimated_time,
            )
        console.print(gap_table)

    if result.industry_fit:
        console.print(f"\n[bold]Industry Fit:[/bold] {', '.join(result.industry_fit)}")

    if result.salary_estimate:
        console.print(f"\n[bold]Salary Estimate:[/bold] {result.salary_estimate}")

    if result.overall_assessment:
        console.print(Panel(result.overall_assessment, title="Overall Assessment", border_style="blue"))

    console.print(f"\n[dim]Tokens used: {result.token_usage.total_tokens}[/dim]")


@main.command()
@click.argument("resume_a")
@click.argument("resume_b")
@click.option("--job", "-j", default=None, help="Job description text or file path")
def compare(resume_a: str, resume_b: str, job: str | None):
    """Side-by-side comparison of two resumes."""
    asyncio.run(_compare(resume_a, resume_b, job))


async def _compare(resume_a: str, resume_b: str, job: str | None):
    config = get_config()
    text_a = _get_resume_text(resume_a)
    parsed_a = parse_resume(text_a)
    text_b = _get_resume_text(resume_b)
    parsed_b = parse_resume(text_b)
    jd_text = _get_job_description(job)

    with console.status("Comparing resumes..."):
        result = await compare_resumes(text_a, parsed_a, text_b, parsed_b, config, jd_text)

    console.print("\n[bold]Resume Comparison[/bold]")
    console.print(f"  Resume A: {resume_a}")
    console.print(f"  Resume B: {resume_b}")

    winner = result.get("winner", "tie")
    winner_display = {"A": f"[green]{resume_a}[/green]", "B": f"[green]{resume_b}[/green]", "tie": "[yellow]Tie[/yellow]"}
    console.print(f"\n  [bold]Winner: {winner_display.get(winner, winner)}[/bold]")

    dimensions = result.get("dimensions", {})
    if dimensions:
        table = Table(show_header=True, header_style="bold")
        table.add_column("Dimension")
        table.add_column("Winner")
        table.add_column("Explanation")
        for dim_name, dim_data in dimensions.items():
            dim_winner = dim_data.get("winner", "tie")
            table.add_row(
                dim_name.title(),
                winner_display.get(dim_winner, dim_winner),
                dim_data.get("explanation", ""),
            )
        console.print(table)

    if result.get("recommendation"):
        console.print(f"\n[bold]Recommendation:[/bold] {result['recommendation']}")

    # Save comparison to DB
    tokens_used = result.get("token_usage", {}).get("total_tokens", 0)
    save_comparison(
        Path(resume_a).name, Path(resume_b).name,
        jd_text, result, tokens_used, config,
    )


@main.command()
@click.option("--limit", "-l", default=20, help="Number of records to show")
@click.option("--name", "-n", default=None, help="Filter by resume name")
@click.option("--comparisons", "-c", is_flag=True, help="Show comparison history")
def history(limit: int, name: str | None, comparisons: bool):
    """View analysis and comparison history."""
    config = get_config()

    if comparisons:
        records = get_comparison_history(limit, config)
        if not records:
            console.print("[yellow]No comparison history found.[/yellow]")
            return

        table = Table(title="Comparison History", show_header=True, header_style="bold")
        table.add_column("ID", width=6)
        table.add_column("Resume A", width=25)
        table.add_column("Resume B", width=25)
        table.add_column("Tokens", width=10)
        table.add_column("Date", width=20)

        for r in records:
            table.add_row(
                str(r["id"]),
                r["resume_a_name"],
                r["resume_b_name"],
                str(r["tokens_used"]),
                r["created_at"][:19],
            )
        console.print(table)
    else:
        records = get_history(limit, name, config)
        if not records:
            console.print("[yellow]No analysis history found.[/yellow]")
            return

        table = Table(title="Analysis History", show_header=True, header_style="bold")
        table.add_column("ID", width=6)
        table.add_column("Resume", width=25)
        table.add_column("Tokens", width=10)
        table.add_column("Date", width=20)

        for r in records:
            table.add_row(
                str(r["id"]),
                r["resume_name"],
                str(r["tokens_used"]),
                r["created_at"][:19],
            )
        console.print(table)


if __name__ == "__main__":
    main()
