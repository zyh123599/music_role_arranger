"""Bilingual labels for the annotation enums.

The enum id is the value that reaches disk. These helpers only decide how it is
*rendered*, so a Streamlit widget keeps enum ids as its options and uses
``option_label`` as its ``format_func``.

Entries whose description is ``UNDEFINED_MARK`` have no authoritative
definition anywhere in the project (schemas carry no enum descriptions). They
are surfaced as "awaiting definition" rather than filled with invented
musicology. See GLOSSARY_REVIEW.md.
"""
from __future__ import annotations

from src.ui.i18n import load_terms, resolve_lang, t

UNDEFINED_MARK = "[?]"


def _entry(enum_id: str) -> dict[str, str]:
    return load_terms().get(enum_id, {})


def label(enum_id: str, lang: str | None = None) -> str:
    lang = resolve_lang(lang)
    entry = _entry(enum_id)
    return entry.get(f"{lang}_label") or enum_id


def description(enum_id: str, lang: str | None = None) -> str | None:
    """Return the localized description, or None when it is undefined."""
    lang = resolve_lang(lang)
    desc = _entry(enum_id).get(f"{lang}_desc")
    if not desc or desc == UNDEFINED_MARK:
        return None
    return desc


def option_label(enum_id: str, lang: str | None = None) -> str:
    """Render an enum for display while keeping the id visible and verbatim."""
    shown = label(enum_id, lang)
    return enum_id if shown == enum_id else f"{shown} ({enum_id})"


def help_text(enum_ids: list[str], lang: str | None = None) -> str:
    """Build one tooltip covering every option of a widget."""
    lines = []
    for enum_id in enum_ids:
        desc = description(enum_id, lang)
        body = desc if desc else t("terms.undefined", lang=lang)
        lines.append(f"- **{option_label(enum_id, lang)}**: {body}")
    return "\n".join(lines)


def undefined_ids(enum_ids: list[str]) -> list[str]:
    return [e for e in enum_ids if _entry(e).get("zh_desc", UNDEFINED_MARK) == UNDEFINED_MARK]
