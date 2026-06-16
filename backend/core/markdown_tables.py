"""Normalize Markdown pipe tables when LLMs glue rows onto one line (breaks marked.js tables).

This is a *defensive* layer. With the GPT-5.4-style prompt contract in
``src/react_agent/prompts.py`` (``<gfm_table_contract>`` + ``<verification_loop>``)
the model should already emit one row per line. We log every time a repair
actually changes the output so we can monitor whether the band-aid is still
needed and remove it once it stops firing.
"""

from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)


def repair_glued_gfm_tables(text: str) -> str:
    """Insert missing newlines so GFM pipe tables parse (marked.js / GitHub-flavored Markdown).

    Models sometimes emit ``... prose | Field | Value | | :--- | ...`` without
    line breaks between rows. We detect the most common patterns and split
    them, then log a single INFO line noting the number of mutations applied
    so we can track how often this still fires in production.
    """
    if not text or "|" not in text:
        return text

    original = text
    s = text
    mutations: list[str] = []

    def _apply(label: str, pattern: str, repl: str, *, flags: int = 0) -> None:
        nonlocal s
        new_s, n = re.subn(pattern, repl, s, flags=flags)
        if n:
            mutations.append(f"{label}×{n}")
            s = new_s

    # Prose runs into a Field | Value summary table.
    _apply(
        "prose→summary",
        r"([\.\!\?\w])(\s+)\|\s*Field\s*\|\s*Value\s*\|",
        r"\1\n\n| Field | Value |",
        flags=re.IGNORECASE,
    )

    _apply(
        "boldtitle→summary",
        r"(\*{2}[^*\n]+\*{2})\s+\|\s*Field\s*\|\s*Value\s*\|",
        r"\1\n\n| Field | Value |",
        flags=re.IGNORECASE,
    )

    _apply(
        "leadgen→summary",
        r"(Lead generation complete)\s+\|\s*Field\s*\|\s*Value\s*\|",
        r"\1\n\n| Field | Value |",
        flags=re.IGNORECASE,
    )

    # Header row glued to separator row (critical fix — preserves trailing pipes).
    _apply(
        "header→sep",
        r"\|\s*Field\s*\|\s*Value\s*\|\s+\|\s*:---",
        "| Field | Value |\n| :---",
        flags=re.IGNORECASE,
    )

    prev = None
    iter_count = 0
    for _ in range(48):
        prev = s
        iter_count += 1
        # Two-cell sep row → first summary data row (Generated / Category / …).
        _apply(
            "sep→summaryrow",
            r"\|\s*:---\s*\|\s*:---\s*\|\s+\|\s+(?=Generated\b|Category\b|Persona\b|Strategy\b)",
            "| :--- | :--- |\n| ",
            flags=re.IGNORECASE,
        )
        # Preview tables: sep row → numbered row (# column).
        _apply(
            "sep→numrow",
            r"(\|\s*:---[^\n]*?\|)\s+\|\s+\|\s+(?=\d+\s*\|)",
            r"\1\n| ",
        )
        # Bold cell rows glued after prior row.
        _apply(
            "row→boldrow",
            r"(\|[^\n]*?\|)\s+\|\s+\|\s+(?=\*\*[^\|\n]+\*\*\s*\|)",
            r"\1\n",
        )
        if s == prev:
            break

    s = re.sub(r"\n{3,}", "\n\n", s)
    s = s.strip()

    if mutations:
        # Single INFO line per repair so we can grep production logs and decide
        # when to retire this regex layer entirely.
        logger.info(
            "repair_glued_gfm_tables: applied %d mutation type(s) | %s | passes=%d | size %d→%d",
            len(mutations),
            " ".join(mutations),
            iter_count,
            len(original),
            len(s),
        )
    return s
