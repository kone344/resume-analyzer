"""Extract structured data from resume text: contact info, experience, education, skills."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class ContactInfo:
    name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    github: str = ""
    website: str = ""


@dataclass
class ExperienceEntry:
    title: str = ""
    company: str = ""
    dates: str = ""
    description: str = ""
    achievements: list[str] = field(default_factory=list)


@dataclass
class EducationEntry:
    degree: str = ""
    institution: str = ""
    dates: str = ""
    field_of_study: str = ""
    gpa: str = ""


@dataclass
class ParsedResume:
    contact: ContactInfo = field(default_factory=ContactInfo)
    summary: str = ""
    experience: list[ExperienceEntry] = field(default_factory=list)
    education: list[EducationEntry] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    certifications: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=list)
    projects: list[dict] = field(default_factory=list)
    sections_found: list[str] = field(default_factory=list)
    raw_text: str = ""

    def to_dict(self) -> dict:
        """Convert to a plain dictionary."""
        return {
            "contact": {
                "name": self.contact.name,
                "email": self.contact.email,
                "phone": self.contact.phone,
                "location": self.contact.location,
                "linkedin": self.contact.linkedin,
                "github": self.contact.github,
                "website": self.contact.website,
            },
            "summary": self.summary,
            "experience": [
                {"title": e.title, "company": e.company, "dates": e.dates,
                 "description": e.description, "achievements": e.achievements}
                for e in self.experience
            ],
            "education": [
                {"degree": e.degree, "institution": e.institution, "dates": e.dates,
                 "field_of_study": e.field_of_study, "gpa": e.gpa}
                for e in self.education
            ],
            "skills": self.skills,
            "certifications": self.certifications,
            "languages": self.languages,
            "projects": self.projects,
            "sections_found": self.sections_found,
        }


# ---------------------------------------------------------------------------
# Regex helpers
# ---------------------------------------------------------------------------
_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
_PHONE_RE = re.compile(r"[\+]?[(]?[0-9]{1,4}[)]?[-\s./0-9]{7,15}")
_LINKEDIN_RE = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w\-]+", re.IGNORECASE)
_GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[\w\-]+", re.IGNORECASE)
_URL_RE = re.compile(r"https?://[\w\-._~:/?#\[\]@!$&'()*+,;=%]+")

_SECTION_HEADERS = {
    "summary": ["summary", "profile", "objective", "about me", "professional summary"],
    "experience": ["experience", "work experience", "employment", "professional experience",
                    "work history", "career history"],
    "education": ["education", "academic background", "qualifications"],
    "skills": ["skills", "technical skills", "competencies", "core competencies",
               "technologies", "tech stack"],
    "certifications": ["certifications", "certificates", "licenses"],
    "languages": ["languages", "language proficiency"],
    "projects": ["projects", "personal projects", "side projects"],
}


def _find_section_bounds(text: str) -> dict[str, tuple[int, int]]:
    """Identify section start/end positions in resume text."""
    lines = text.split("\n")
    sections: list[tuple[str, int]] = []

    for idx, line in enumerate(lines):
        stripped = line.strip().lower().rstrip(":").strip()
        if len(stripped) > 60:
            continue
        for section_key, aliases in _SECTION_HEADERS.items():
            if stripped in aliases or any(stripped.startswith(a) for a in aliases):
                sections.append((section_key, idx))
                break

    bounds: dict[str, tuple[int, int]] = {}
    for i, (sec, start_line) in enumerate(sections):
        end_line = sections[i + 1][1] if i + 1 < len(sections) else len(lines)
        bounds[sec] = (start_line, end_line)
    return bounds


def _extract_section_text(text: str, bounds: dict, section: str) -> str:
    """Get raw text for a section."""
    if section not in bounds:
        return ""
    start, end = bounds[section]
    lines = text.split("\n")
    return "\n".join(lines[start:end])


def _extract_contact(text: str) -> ContactInfo:
    """Extract contact information using regex."""
    info = ContactInfo()
    emails = _EMAIL_RE.findall(text)
    if emails:
        info.email = emails[0]

    phones = _PHONE_RE.findall(text)
    if phones:
        info.phone = phones[0].strip()

    linkedin = _LINKEDIN_RE.findall(text)
    if linkedin:
        info.linkedin = linkedin[0]

    github = _GITHUB_RE.findall(text)
    if github:
        info.github = github[0]

    # Name heuristic: first non-empty line that doesn't look like contact data
    lines = text.strip().split("\n")
    for line in lines[:5]:
        stripped = line.strip()
        if not stripped:
            continue
        if _EMAIL_RE.search(stripped) or _PHONE_RE.search(stripped):
            continue
        if _URL_RE.search(stripped) and len(stripped) < 60:
            continue
        if len(stripped) > 2 and len(stripped) < 80:
            info.name = stripped
            break

    return info


def _parse_experience(text: str) -> list[ExperienceEntry]:
    """Parse experience entries from section text."""
    entries: list[ExperienceEntry] = []
    if not text:
        return entries

    # Split on common date patterns as entry separators
    chunks = re.split(r"\n(?=[A-Z].*\d{4})", text)

    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        entry = ExperienceEntry()
        lines = chunk.split("\n")
        first_line = lines[0].strip()

        # Try to extract title and company from first line
        if " at " in first_line.lower():
            parts = first_line.split(" at ", 1)
            entry.title = parts[0].strip()
            entry.company = parts[1].strip()
        elif " - " in first_line:
            parts = first_line.split(" - ", 1)
            entry.title = parts[0].strip()
            entry.company = parts[1].strip()
        elif " | " in first_line:
            parts = first_line.split(" | ", 1)
            entry.title = parts[0].strip()
            entry.company = parts[1].strip()
        else:
            entry.title = first_line

        # Extract dates
        date_match = re.search(
            r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*\d{4}"
            r"|(?:19|20)\d{2})\s*[-\u2013to]+\s*((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s*\d{4}|(?:19|20)\d{2}|Present|Current|Now)",
            chunk, re.IGNORECASE
        )
        if date_match:
            entry.dates = f"{date_match.group(1)} - {date_match.group(2)}"

        # Extract bullet points as achievements
        bullets = re.findall(r"^[•\-\*\u2022]\s*(.+)$", chunk, re.MULTILINE)
        entry.achievements = [b.strip() for b in bullets if b.strip()]

        if entry.title or entry.company or entry.achievements:
            entries.append(entry)

    return entries


def _parse_education(text: str) -> list[EducationEntry]:
    """Parse education entries."""
    entries: list[EducationEntry] = []
    if not text:
        return entries

    chunks = re.split(r"\n(?=[A-Z])", text)
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        entry = EducationEntry()
        lines = chunk.split("\n")

        degree_keywords = ["bachelor", "master", "phd", "doctorate", "associate",
                           "b.s.", "m.s.", "b.a.", "m.a.", "mba", "b.sc.", "m.sc.",
                           "diploma", "certificate"]
        for line in lines:
            lower = line.lower()
            if any(kw in lower for kw in degree_keywords):
                entry.degree = line.strip()
                break

        if lines:
            # Heuristic: institution is often the line after degree or first line
            for line in lines:
                if line.strip() and line.strip() != entry.degree:
                    entry.institution = line.strip()
                    break

        date_match = re.search(r"((?:19|20)\d{2})\s*[-\u2013to]+\s*((?:19|20)\d{2}|Present)", chunk, re.IGNORECASE)
        if date_match:
            entry.dates = f"{date_match.group(1)} - {date_match.group(2)}"

        gpa_match = re.search(r"GPA[:\s]*([\d.]+)", chunk, re.IGNORECASE)
        if gpa_match:
            entry.gpa = gpa_match.group(1)

        if entry.degree or entry.institution:
            entries.append(entry)

    return entries


def _extract_skills(text: str) -> list[str]:
    """Extract skills from skills section text."""
    if not text:
        return []
    # Remove the header line
    lines = text.split("\n")[1:] if "\n" in text else [text]
    full = " ".join(lines)
    # Split on commas, pipes, or bullets
    raw = re.split(r"[,|•\u2022]\s*", full)
    skills = [s.strip().rstrip(".") for s in raw if s.strip() and len(s.strip()) < 50]
    return skills


def _extract_list_items(text: str) -> list[str]:
    """Generic list extraction from a section."""
    if not text:
        return []
    lines = text.split("\n")[1:] if "\n" in text else [text]
    items = []
    for line in lines:
        stripped = line.strip().lstrip("•-*\u2022").strip()
        if stripped:
            items.append(stripped)
    return items


def parse_resume(text: str) -> ParsedResume:
    """Parse resume text into structured data.

    Args:
        text: Raw resume text.

    Returns:
        ParsedResume with extracted fields.
    """
    result = ParsedResume(raw_text=text)
    result.contact = _extract_contact(text)

    bounds = _find_section_bounds(text)
    result.sections_found = list(bounds.keys())

    if "summary" in bounds:
        sec_text = _extract_section_text(text, bounds, "summary")
        # Remove the header line itself
        lines = sec_text.split("\n")
        result.summary = "\n".join(lines[1:]).strip() if lines else sec_text

    if "experience" in bounds:
        sec_text = _extract_section_text(text, bounds, "experience")
        result.experience = _parse_experience(sec_text)

    if "education" in bounds:
        sec_text = _extract_section_text(text, bounds, "education")
        result.education = _parse_education(sec_text)

    if "skills" in bounds:
        sec_text = _extract_section_text(text, bounds, "skills")
        result.skills = _extract_skills(sec_text)

    if "certifications" in bounds:
        sec_text = _extract_section_text(text, bounds, "certifications")
        result.certifications = _extract_list_items(sec_text)

    if "languages" in bounds:
        sec_text = _extract_section_text(text, bounds, "languages")
        result.languages = _extract_list_items(sec_text)

    return result
