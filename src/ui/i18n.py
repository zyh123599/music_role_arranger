"""Display-layer internationalisation.

Only user-visible text passes through here. Enum ids, schema field names,
annotation status values (draft/review/final), file names and everything that
reaches disk stay in their original form -- translation never touches the data
layer.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
LOCALES_DIR = ROOT / "locales"

DEFAULT_LANG = "zh"
SUPPORTED_LANGS = ("zh", "en")

# Shown when a key is missing, so a gap is loud in the UI instead of silent.
MISSING_PREFIX = "⟨"  # i18n-exempt
MISSING_SUFFIX = "⟩"  # i18n-exempt


@lru_cache(maxsize=len(SUPPORTED_LANGS))
def load_locale(lang: str) -> dict[str, str]:
    if lang not in SUPPORTED_LANGS:
        lang = DEFAULT_LANG
    path = LOCALES_DIR / f"{lang}.json"
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_terms() -> dict[str, dict[str, str]]:
    with (LOCALES_DIR / "terms.json").open("r", encoding="utf-8") as f:
        return json.load(f)


def resolve_lang(explicit: str | None = None) -> str:
    """Pick the active language without importing streamlit at module scope.

    Order: explicit argument, then st.session_state, then the ``lang`` query
    param, then the persisted preference, then the default.
    """
    if explicit in SUPPORTED_LANGS:
        return explicit
    try:
        import streamlit as st
    except ModuleNotFoundError:
        return DEFAULT_LANG
    state_lang = st.session_state.get("lang")
    if state_lang in SUPPORTED_LANGS:
        return state_lang
    try:
        query_lang = st.query_params.get("lang")
    except Exception:
        query_lang = None
    if query_lang in SUPPORTED_LANGS:
        return query_lang
    return DEFAULT_LANG


def t(key: str, lang: str | None = None, **kwargs: Any) -> str:
    """Translate ``key``; unknown keys render as ⟨key⟩ rather than raising."""
    catalog = load_locale(resolve_lang(lang))
    template = catalog.get(key)
    if template is None:
        return f"{MISSING_PREFIX}{key}{MISSING_SUFFIX}"
    if not kwargs:
        return template
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError):
        return template


def missing_keys(lang: str, keys: list[str]) -> list[str]:
    catalog = load_locale(lang)
    return [k for k in keys if k not in catalog]
