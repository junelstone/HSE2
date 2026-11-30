"""Legal pages (legal notice, privacy policy, terms of use) and their settings.

Texts live in ``legal/<page>_<lang>.md`` with ``{placeholders}`` filled from
``legal/settings.yaml``. An empty setting is shown as ``[name]`` so a missing
detail is visible instead of silently blank.
"""

from __future__ import annotations

from pathlib import Path

import yaml

LEGAL_DIR = Path(__file__).resolve().parent.parent / "legal"
PAGES = ("notice", "privacy", "terms")


class _Blanks(dict):
    def __missing__(self, key):
        return f"[{key}]"


def load_settings(directory: Path | str = LEGAL_DIR) -> dict:
    with open(Path(directory) / "settings.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def missing_settings(settings: dict) -> list:
    return [k for k, v in settings.items() if v in (None, "")]


def render(page: str, lang: str, settings: dict | None = None, directory: Path | str = LEGAL_DIR) -> str:
    if page not in PAGES:
        raise ValueError(f"unknown legal page: {page}")
    lang = lang if lang in ("fr", "en") else "fr"
    settings = load_settings(directory) if settings is None else settings
    values = _Blanks({k: v for k, v in settings.items() if v not in (None, "")})
    text = (Path(directory) / f"{page}_{lang}.md").read_text(encoding="utf-8")
    return text.format_map(values)


def retention(settings: dict | None = None) -> tuple[int, int]:
    """(days to keep abandoned drafts, years to keep inspections)."""
    settings = load_settings() if settings is None else settings
    return int(settings.get("draft_retention_days") or 30), int(settings.get("report_retention_years") or 5)
