#!/usr/bin/env python
"""Fail when user-visible text is hardcoded in the display layer.

Scope is the display layer only -- ``apps/`` and ``src/ui/``. Everything under
``src/`` and ``scripts/`` is the data/CLI layer, where English log and error
strings are not UI copy.

Two rules:

1. No string literal containing non-ASCII characters.
2. No string literal passed as the first positional argument to a Streamlit
   function that renders text (a label, heading, body or button caption).

Append ``# i18n-exempt`` to a line to opt it out.
"""
from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCAN_TARGETS = ("apps", "src/ui")
EXEMPT_MARKER = "# i18n-exempt"

# Streamlit calls whose first positional argument is shown to the user.
TEXT_FIRST_ARG = {
    "title", "header", "subheader", "caption", "markdown", "text", "write",
    "info", "success", "warning", "error", "exception",
    "button", "download_button", "checkbox", "toggle", "radio", "selectbox",
    "multiselect", "slider", "select_slider", "text_input", "text_area",
    "number_input", "date_input", "time_input", "file_uploader", "color_picker",
    "expander", "metric", "progress",
}


class Violation:
    def __init__(self, path: Path, line: int, rule: str, snippet: str) -> None:
        self.path = path
        self.line = line
        self.rule = rule
        self.snippet = snippet

    def __str__(self) -> str:
        rel = self.path.relative_to(ROOT)
        return f"{rel}:{self.line}: [{self.rule}] {self.snippet}"


def _is_streamlit_text_call(node: ast.Call) -> bool:
    """Match st.write(...) and column.write(...) style calls."""
    func = node.func
    if not isinstance(func, ast.Attribute):
        return False
    return func.attr in TEXT_FIRST_ARG


def _literal(node: ast.expr) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _docstring_nodes(tree: ast.AST) -> set[int]:
    """Docstrings are developer prose, not UI copy."""
    found: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", [])
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                if isinstance(body[0].value.value, str):
                    found.add(id(body[0].value))
    return found


def scan_file(path: Path) -> list[Violation]:
    source = path.read_text(encoding="utf-8")
    lines = source.splitlines()
    tree = ast.parse(source, filename=str(path))
    docstrings = _docstring_nodes(tree)
    violations: list[Violation] = []

    def exempt(lineno: int) -> bool:
        return 0 < lineno <= len(lines) and EXEMPT_MARKER in lines[lineno - 1]

    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
            if not node.value.isascii() and not exempt(node.lineno):
                violations.append(Violation(path, node.lineno, "non-ascii-literal", node.value[:40]))

        if isinstance(node, ast.Call) and _is_streamlit_text_call(node) and node.args:
            text = _literal(node.args[0])
            if text is not None and text.strip() and not exempt(node.lineno):
                violations.append(
                    Violation(path, node.lineno, f"hardcoded-{node.func.attr}-label", text[:40])
                )
    return violations


def iter_files() -> list[Path]:
    files: list[Path] = []
    for target in SCAN_TARGETS:
        base = ROOT / target
        if base.is_dir():
            files.extend(sorted(base.rglob("*.py")))
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    violations: list[Violation] = []
    files = iter_files()
    for path in files:
        violations.extend(scan_file(path))

    if violations:
        for violation in violations:
            print(str(violation), file=sys.stderr)
        print(f"\n{len(violations)} hardcoded user-visible string(s) in {len(files)} file(s).", file=sys.stderr)
        return 1
    if not args.quiet:
        print(f"OK: no hardcoded user-visible strings in {len(files)} file(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
