"""Render consistency-check results as plain bilingual language.

``src.annotation.consistency`` is used unmodified. Its ``message`` field embeds
concrete ids and stays verbatim as technical detail; the human explanation and
the fix suggestion come from the locale catalog, keyed by the check's ``code``.
"""
from __future__ import annotations

from typing import Any

from src.ui.i18n import MISSING_PREFIX, t

UNKNOWN_CODE = "UNKNOWN_CODE"


def explain(item: dict[str, str], lang: str | None = None) -> dict[str, str]:
    code = item.get("code", UNKNOWN_CODE)
    message = t(f"consistency.{code}.msg", lang=lang)
    if message.startswith(MISSING_PREFIX):
        message = t(f"consistency.{UNKNOWN_CODE}.msg", lang=lang, code=code)
        fix = t(f"consistency.{UNKNOWN_CODE}.fix", lang=lang)
    else:
        fix = t(f"consistency.{code}.fix", lang=lang)
    return {
        "code": code,
        "message": message,
        "fix": fix,
        "detail": item.get("message", ""),
    }


def explain_report(report: dict[str, Any], lang: str | None = None) -> dict[str, Any]:
    return {
        "ok": report.get("ok", False),
        "errors": [explain(e, lang) for e in report.get("errors", [])],
        "warnings": [explain(w, lang) for w in report.get("warnings", [])],
    }
