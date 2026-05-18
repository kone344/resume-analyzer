```
  ____                          _                         
 |  _ \ ___ _ __ ___  __ _  __| | ___ _ __ ___  ___  ___ 
 | |_) / _ \ '__/ _ \/ _` |/ _` |/ _ \ '__/ _ \/ __|/ _ \
 |  _ <  __/ | |  __/ (_| | (_| |  __/ | | (_) \__ \  __/
 |_| \_\___|_|  \___|\__,_|\__,_|\___|_|  \___/|___/\___|
                                                          
  / ___|  __ _ _ __   __| | ___| |_ ___ _ __              
  \___ \ / _` | '_ \ / _` |/ _ \ __/ _ \ '__|             
   ___) | (_| | | | | (_| |  __/ ||  __/ |                
  |____/ \__,_|_| |_|\__,_|\___|\__\___|_|                
```

# Resume Analyzer

LLM-powered resume analysis, scoring, and improvement tool. Analyze resumes against job descriptions, score candidates, identify skill gaps, and generate actionable improvement suggestions.

## Features

- **Multi-format Support**: Load resumes from PDF, DOCX, and plain text files
- **LLM-Powered Scoring**: Score resumes on relevance, completeness, and clarity (0-100)
- **Job Matching**: Match resumes against job descriptions with keyword analysis
- **ATS Compatibility**: Automated Applicant Tracking System compatibility scoring
- **Keyword Analysis**: Weighted keyword matching with required/preferred categorization
- **Improvement Suggestions**: Actionable suggestions for skills, wording, formatting
- **Deep Analysis**: Career trajectory, skill gaps, strengths and weaknesses
- **Side-by-Side Comparison**: Compare two resumes directly
- **Multiple Report Formats**: Markdown, HTML, and JSON output
- **History Tracking**: SQLite database for analysis history and comparisons
- **Token Tracking**: Monitor LLM token usage per analysis
- **Configurable**: YAML config file with environment variable overrides

## Installation

```bash
# Clone the repository
cd resume-analyzer

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/macOS
# venv\Scripts\activate   # Windows

# Install dependencies
pip install -r requirements.txt

# Or install as a package
pip install -e .
```

## Configuration

### Environment Variables

Copy `.env.example` to `.env` and configure:

```bash
cp .env.example .env
```

| Variable | Description | Default |
|----------|-------------|---------|
| `LLM_API_KEY` | API key for OpenAI-compatible service | (required) |
| `LLM_API_BASE_URL` | API base URL | `https://api.openai.com/v1` |
| `LLM_MODEL` | Model name | `gpt-4o` |
| `MAX_TOKENS` | Max tokens per request | `4096` |
| `LLM_TEMPERATURE` | Response temperature | `0.3` |
| `DATABASE_PATH` | SQLite database path | `data/resume_analyzer.db` |
| `REPORTS_DIR` | Report output directory | `reports` |
| `LOG_LEVEL` | Logging level | `INFO` |

### YAML Configuration

Copy `config.example.yaml` to `config.yaml` for advanced configuration:

```bash
cp config.example.yaml config.yaml
```

The YAML config supports scoring weights, ATS checks, keyword matching settings, and more.

## Usage

### Analyze a Resume (Full Analysis)

```bash
# Full analysis with all components
resume-analyzer analyze resume.pdf

# With a job description
resume-analyzer analyze resume.pdf --job job_description.txt

# Output as HTML
resume-analyzer analyze resume.pdf --format html --output report.html

# JSON output
resume-analyzer analyze resume.pdf --format json

# Skip saving to database
resume-analyzer analyze resume.pdf --no-save
```

### Score a Resume

```bash
# Basic scoring
resume-analyzer score resume.pdf

# Score against a specific job
resume-analyzer score resume.pdf --job "Senior Python Developer with 5+ years experience..."
```

### Match Against Job Description

```bash
resume-analyzer match resume.pdf job_description.txt

# Job description from a file
resume-analyzer match resume.pdf /path/to/job_posting.txt
```

### Suggest Improvements

```bash
# General suggestions
resume-analyzer suggest resume.pdf

# Targeted suggestions for a specific role
resume-analyzer suggest resume.pdf --job job_description.txt
```

### Deep Analysis

```bash
# Career trajectory and skill gap analysis
resume-analyzer deep resume.pdf

# Targeted deep analysis
resume-analyzer deep resume.pdf --job job_description.txt
```

### Compare Resumes

```bash
resume-analyzer compare resume_a.pdf resume_b.pdf

# Compare against a specific job
resume-analyzer compare resume_a.pdf resume_b.pdf --job job_description.txt
```

### View History

```bash
# Analysis history
resume-analyzer history

# Last 50 records
resume-analyzer history --limit 50

# Filter by resume name
resume-analyzer history --name "john_doe.pdf"

# Comparison history
resume-analyzer history --comparisons
```

## Project Structure

```
resume-analyzer/
├── src/
│   ├── __init__.py        # Package version
│   ├── cli.py             # CLI interface (click-based)
│   ├── config.py          # Configuration management (YAML + env vars)
│   ├── loader.py          # Resume file loading (PDF, DOCX, TXT)
│   ├── parser.py          # Structured data extraction
│   ├── scorer.py          # LLM-powered resume scoring
│   ├── matcher.py         # Job matching and keyword analysis
│   ├── suggester.py       # Improvement suggestions
│   ├── analyzer.py        # Deep analysis and comparison
│   ├── report.py          # Report generation (MD, HTML, JSON)
│   ├── database.py        # SQLite history management
│   └── llm.py             # OpenAI-compatible async LLM client
├── .env.example           # Environment variable template
├── config.example.yaml    # YAML configuration template
├── requirements.txt       # Python dependencies
├── pyproject.toml         # Package metadata
└── README.md              # This file
```

## Scoring Dimensions

### Relevance (0-100)
How well the resume content aligns with target roles or a specific job description.

### Completeness (0-100)
Whether all essential sections (contact, summary, experience, education, skills) are present and well-developed.

### Clarity (0-100)
How clear, well-organized, and easy to read the resume is.

### Composite Score
Weighted average: `relevance * 0.4 + completeness * 0.3 + clarity * 0.3`

### ATS Compatibility (0-100)
Evaluates formatting, section structure, and content against common ATS requirements.

## Job Matching

The matcher combines:
- **Keyword Analysis** (40%): Local pattern matching against JD keywords
- **LLM Fit Assessment** (60%): AI-powered semantic matching

Keywords are categorized as:
- **Required**: Must-have qualifications
- **Preferred**: Nice-to-have skills

## Report Formats

### Markdown
Human-readable reports with tables and structured sections.

### HTML
Styled HTML reports with CSS formatting for sharing.

### JSON
Machine-readable output for integration with other tools.

## LLM Provider Compatibility

Works with any OpenAI-compatible API:
- OpenAI (GPT-4o, GPT-4, GPT-3.5)
- Azure OpenAI
- Ollama (local models)
- vLLM
- LiteLLM
- Any OpenAI-compatible proxy

## License

MIT License. See LICENSE file for details.
