"""Configuration management with YAML and environment variable support."""

import os
import yaml
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(_PROJECT_ROOT / ".env")


def _env_or_default(key: str, default: str = "") -> str:
    """Return environment variable value or default."""
    return os.getenv(key, default)


def _substitute_env(value):
    """Recursively substitute ${VAR} references with environment values."""
    if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
        env_key = value[2:-1]
        return _env_or_default(env_key, value)
    return value


def _resolve_env_deep(data):
    """Walk a nested dict/list and substitute env references."""
    if isinstance(data, dict):
        return {k: _resolve_env_deep(v) for k, v in data.items()}
    if isinstance(data, list):
        return [_resolve_env_deep(item) for item in data]
    return _substitute_env(data)


def load_config(config_path: str | Path | None = None) -> dict:
    """Load configuration from YAML file with env var substitution.

    Precedence: environment variables > YAML values.
    """
    cfg: dict = {}

    # Determine config file
    if config_path is None:
        config_path = _PROJECT_ROOT / "config.yaml"
    config_path = Path(config_path)

    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}
        cfg = _resolve_env_deep(raw)

    # Direct env overrides
    cfg.setdefault("llm", {})
    cfg["llm"]["api_key"] = _env_or_default("LLM_API_KEY") or cfg["llm"].get("api_key", "")
    cfg["llm"]["base_url"] = _env_or_default("LLM_API_BASE_URL") or cfg["llm"].get("base_url", "https://api.openai.com/v1")
    cfg["llm"]["model"] = _env_or_default("LLM_MODEL") or cfg["llm"].get("model", "gpt-4o")
    cfg["llm"].setdefault("max_tokens", int(_env_or_default("MAX_TOKENS", "4096")))
    cfg["llm"].setdefault("temperature", float(_env_or_default("LLM_TEMPERATURE", "0.3")))
    cfg["llm"].setdefault("timeout", 120)

    cfg.setdefault("database", {})
    cfg["database"]["path"] = _env_or_default("DATABASE_PATH") or cfg["database"].get("path", "data/resume_analyzer.db")

    cfg.setdefault("reports", {})
    cfg["reports"]["output_dir"] = _env_or_default("REPORTS_DIR") or cfg["reports"].get("output_dir", "reports")

    cfg.setdefault("scoring", {})
    cfg["scoring"].setdefault("weights", {"relevance": 0.4, "completeness": 0.3, "clarity": 0.3})
    cfg["scoring"].setdefault("thresholds", {"excellent": 90, "good": 75, "average": 60, "poor": 40})

    cfg.setdefault("ats", {})
    cfg["ats"].setdefault("check_formatting", True)
    cfg["ats"].setdefault("check_keywords", True)
    cfg["ats"].setdefault("check_sections", True)
    cfg["ats"].setdefault("required_sections", ["contact_info", "experience", "education", "skills"])
    cfg["ats"].setdefault("format_penalties", {"tables": -10, "images": -5, "headers_footers": -3, "columns": -8})

    cfg.setdefault("keywords", {})
    cfg["keywords"].setdefault("case_sensitive", False)
    cfg["keywords"].setdefault("min_match_score", 0.6)
    cfg["keywords"].setdefault("category_weights", {"required_skills": 0.5, "preferred_skills": 0.2, "experience_years": 0.2, "education": 0.1})

    cfg.setdefault("logging", {})
    cfg["logging"].setdefault("level", _env_or_default("LOG_LEVEL", "INFO"))

    return cfg


# Module-level singleton
_config: dict | None = None


def get_config() -> dict:
    """Return cached configuration."""
    global _config
    if _config is None:
        _config = load_config()
    return _config
