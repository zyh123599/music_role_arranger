#!/usr/bin/env python
"""Regenerate GLOSSARY_REVIEW.md from constants.py and locales/terms.json.

The table is generated rather than hand-written so the enum list can never
drift from the code. Provenance is not guessed: every term declares its own
``desc_source``, so a tool-drafted definition can never be mistaken for one
extracted from a project document.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.schemas.constants import HANDOFF_TYPES, ROLES, TECHNIQUES

UNDEFINED = "[?]"

EXTRACTED = "extracted:"
DRAFTED_STANDARD = "drafted:standard-theory"
NEEDS_DECISION = "drafted:needs-project-decision"

PROVENANCE_LABEL = {
    DRAFTED_STANDARD: "✏️ 工具起草（通用乐理）**待审**",
    NEEDS_DECISION: "⚠️ 工具起草，**边界需项目裁定**",
}


def provenance(entry: dict[str, str]) -> str:
    if entry.get("zh_desc", UNDEFINED) == UNDEFINED:
        return "❓ **无权威定义** — 待人工补充"
    source = entry.get("desc_source", "")
    if source.startswith(EXTRACTED):
        doc = source[len(EXTRACTED):]
        return f"✅ 定义提取自 `{doc}`"
    return PROVENANCE_LABEL.get(source, f"❔ 未声明来源（`{source or 'missing'}`）")


def table(title: str, enum_ids: list[str], terms: dict) -> list[str]:
    lines = [f"## {title}（{len(enum_ids)} 项）", ""]
    lines.append("| enum_id | 中文标签 | English label | 描述来源 / provenance |")
    lines.append("|---|---|---|---|")
    for enum_id in enum_ids:
        entry = terms.get(enum_id, {})
        lines.append(
            f"| `{enum_id}` | {entry.get('zh_label', '—')} | {entry.get('en_label', '—')} "
            f"| {provenance(entry)} |"
        )
    lines.append("")
    lines.append("### 定义全文")
    lines.append("")
    for enum_id in enum_ids:
        entry = terms.get(enum_id, {})
        lines.append(f"- **`{enum_id}`** — {provenance(entry)}")
        lines.append(f"  - zh: {entry.get('zh_desc', UNDEFINED)}")
        lines.append(f"  - en: {entry.get('en_desc', UNDEFINED)}")
    lines.append("")
    return lines


def main() -> int:
    terms = json.loads((ROOT / "locales/terms.json").read_text(encoding="utf-8"))

    extracted = [e for e, v in terms.items() if v.get("desc_source", "").startswith(EXTRACTED)]
    standard = [e for e, v in terms.items() if v.get("desc_source") == DRAFTED_STANDARD]
    decision = [e for e, v in terms.items() if v.get("desc_source") == NEEDS_DECISION]
    undefined = [e for e, v in terms.items() if v.get("zh_desc", UNDEFINED) == UNDEFINED]

    out: list[str] = [
        "# 术语对照表（待人工审定） / Glossary Review",
        "",
        "本文件由 `scripts/build_glossary_review.py` 从 `src/schemas/constants.py` 与",
        "`locales/terms.json` 生成，请勿手工编辑表格。",
        "",
        "## 审定须知",
        "",
        "1. **所有中英标签均为工具起草，审定前一律视为草稿。**",
        "2. 5 个 JSON Schema 的枚举**不带任何 `description`**，因此没有任何定义能直接从",
        "   schema 提取。下表的来源标记区分三种情况：",
        "",
        f"   - ✅ **定义提取自项目文档**（{len(extracted)} 条）：原文见对应文件，可直接采信。",
        f"   - ✏️ **工具起草，通用乐理**（{len(standard)} 条）：属音乐学常识，但仍需你确认",
        "     其表述符合本项目的标注口径。",
        f"   - ⚠️ **工具起草，边界需项目裁定**（{len(decision)} 条）：**这些不是靠乐理常识能定死的**，",
        "     它们的边界取决于本项目自己的取舍，必须由你拍板。",
        "",
        "3. 枚举 ID 是数据层的一部分，**永不翻译**；本表只影响界面显示。",
        "4. 唯一给出角色定义的 `notes/annotation_guideline.md` 自称 "
        "\"initial draft for Phase 0 ... should be revised\"，",
        "   且其技法列表使用了**已不存在的旧枚举名**（`REPEATED_PATTERN`、`ORNAMENTAL_FIGURE`、",
        "   `FILL_OR_TRANSITION`、`IMITATION_OR_COUNTERPOINT`）。采信其角色定义时请一并确认时效性。",
        "",
    ]

    if undefined:
        out += ["> 仍有条目没有任何描述：" + ", ".join(f"`{e}`" for e in sorted(undefined)), ""]

    out += [
        "## ⚠️ 需要你裁决的条目",
        "",
        f"共 {len(decision)} 条。工具已给出建议表述，但括号中的判断只有项目方能做：",
        "",
        "| enum_id | 待裁决的问题 |",
        "|---|---|",
        "| `BROKEN_CHORD` | 与 `ARPEGGIO` 的分界：以音区跨度、是否连续展开，还是以是否随和声反复为准？ |",
        "| `BASS_LINE` | 技法 `BASS_LINE` 与角色 `BASS` 的分工：技法只描述写法、角色才描述功能？ |",
        "| `COUNTERPOINT` | 技法 `COUNTERPOINT` 与角色 `COUNTER_MELODY` 的分工同上。 |",
        "| `ORNAMENT_FIGURE` | 技法 `ORNAMENT_FIGURE` 与角色 `ORNAMENT` 的分工同上。 |",
        "| `FILL` | 技法 `FILL` 与角色 `FILL_TRANSITION` 的分工同上。 |",
        "| `INNER_VOICE` | 作为角色，它与 `ACCOMPANIMENT`、`COUNTER_MELODY` 的边界在哪？ |",
        "| `OTHER` | 是否确认为「认得出但无对应标签」？是否要求必填 notes？ |",
        "| `UNKNOWN` | 是否确认为「看不出来」，且与 `OTHER` 互斥？ |",
        "",
        "这四组「技法 vs 角色」同名冲突（`BASS_LINE`/`BASS`、`COUNTERPOINT`/`COUNTER_MELODY`、",
        "`ORNAMENT_FIGURE`/`ORNAMENT`、`FILL`/`FILL_TRANSITION`）是同一个设计问题的四个面：",
        "**技法描述写法、角色描述功能**。工具已按此原则起草，但该原则本身需要你确认。",
        "",
        "---",
        "",
    ]

    out += table("角色 Roles", ROLES, terms)
    out += table("技法 Techniques", TECHNIQUES, terms)
    out += table("交接类型 Handoff Types", HANDOFF_TYPES, terms)

    out += [
        "---",
        "",
        "## 备注",
        "",
        "- `UNKNOWN` 同时出现在 `TECHNIQUES` 与 `THEME_VARIANTS` 中。本表按任务范围"
        "（8 角色 + 18 技法 + 5 交接 = 31 条）收录，其条目服务于技法语境。",
        "- `AMBIGUOUS`（交接类型）与 `AMBIGUOUS_NONE`（角色）是两个不同枚举，勿混淆。",
        "",
    ]

    path = ROOT / "GLOSSARY_REVIEW.md"
    path.write_text("\n".join(out), encoding="utf-8")
    print(
        f"Wrote {path}: {len(terms)} terms "
        f"({len(extracted)} extracted, {len(standard)} drafted-standard, "
        f"{len(decision)} need a project decision, {len(undefined)} undefined)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
