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

from src.schemas.constants import (
    HANDOFF_TYPES,
    REASON_CODES,
    ROLES,
    TECHNIQUES,
    THEME_VARIANTS,
)

UNDEFINED = "[?]"

EXTRACTED = "extracted:"
DRAFTED_STANDARD = "drafted:standard-theory"
NEEDS_DECISION = "drafted:needs-project-decision"
RULED = "ruled:"

PROVENANCE_LABEL = {
    DRAFTED_STANDARD: "✏️ 工具起草（通用乐理）**待审**",
    NEEDS_DECISION: "⚠️ 工具起草，**边界需项目裁定**",
}

# What each ruling actually settled. Keyed by enum so the record cannot drift
# from the term it describes; a term marked ``ruled:`` with no entry here is
# reported as an omission rather than quietly dropped from the table.
RULINGS = {
    "BASS_LINE": "技法只描述写法，功能判断归角色 `BASS`；**同名技法与角色不联动**，标一个不必标另一个。",
    "COUNTERPOINT": "技法只描述写法，功能判断归角色 `COUNTER_MELODY`；同名不联动（`PRIMARY_MELODY` 声部也可带此技法）。",
    "ORNAMENT_FIGURE": "技法只描述写法，功能判断归角色 `ORNAMENT`；同名不联动。",
    "FILL": "技法只描述写法，功能判断归角色 `FILL_TRANSITION`；同名不联动。",
    "INNER_VOICE": "定为**剩余类**。判定顺序：`COUNTER_MELODY` → `ACCOMPANIMENT` → 都不成立才用 `INNER_VOICE`。",
    "BROKEN_CHORD": "与 `ARPEGGIO` 的主判据＝**音型是否随每次和声原样反复**（可由 MIDI 特征复算），跨度 ≤ 八度为辅助判据。",
    "OTHER": "确认为「认得出但无对应标签」，且**必须填写备注**说明是什么写法（`TECHNIQUE_OTHER_WITHOUT_NOTES`）。",
    "UNKNOWN": "确认为「看不出来」，且在 techniques 数组中**必须独占**（`TECHNIQUE_UNKNOWN_NOT_EXCLUSIVE`）。",
}


def provenance(entry: dict[str, str]) -> str:
    if entry.get("zh_desc", UNDEFINED) == UNDEFINED:
        return "❓ **无权威定义** — 待人工补充"
    source = entry.get("desc_source", "")
    if source.startswith(EXTRACTED):
        doc = source[len(EXTRACTED):]
        return f"✅ 定义提取自 `{doc}`"
    if source.startswith(RULED):
        return f"🔒 **项目已裁决**（`{source[len(RULED):]}`）"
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
    ruled = [e for e, v in terms.items() if v.get("desc_source", "").startswith(RULED)]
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
        "   schema 提取。下表的来源标记区分这些情况：",
        "",
    ]

    # Only describe the buckets that actually have members: a "（0 条）" bullet
    # reads as a live obligation when there is none.
    if extracted:
        out += [f"   - ✅ **定义提取自项目文档**（{len(extracted)} 条）：原文见对应文件，可直接采信。"]
    if standard:
        out += [
            f"   - ✏️ **工具起草，通用乐理**（{len(standard)} 条）：属音乐学常识，但仍需你确认",
            "     其表述符合本项目的标注口径。",
        ]
    if decision:
        out += [
            f"   - ⚠️ **工具起草，边界需项目裁定**（{len(decision)} 条）：**这些不是靠乐理常识能定死的**，",
            "     它们的边界取决于本项目自己的取舍，必须由你拍板。",
        ]
    if ruled:
        out += [f"   - 🔒 **项目已裁决**（{len(ruled)} 条）：边界曾需拍板，现已由项目决定并落库，见下节。"]

    out += [
        "",
        "3. 枚举 ID 是数据层的一部分，**永不翻译**；本表只影响界面显示。",
        "",
    ]

    if undefined:
        out += ["> 仍有条目没有任何描述：" + ", ".join(f"`{e}`" for e in sorted(undefined)), ""]

    if decision:
        out += [
            "## ⚠️ 需要你裁决的条目",
            "",
            f"共 {len(decision)} 条，边界取决于本项目的取舍，工具无法代为决定：",
            "",
            "| enum_id | 待裁决的问题 |",
            "|---|---|",
        ]
        out += [f"| `{e}` | 见该条描述中标注的开放问题 |" for e in sorted(decision)]
        out += ["", "---", ""]

    if ruled:
        out += [
            "## 🔒 已裁决的条目",
            "",
            f"共 {len(ruled)} 条。裁决已写入 `locales/terms.json` 的描述本身，"
            "并由 `desc_source` 标记为不可退回；",
            "下表只是可读摘要，权威表述以定义全文为准。",
            "",
            "| enum_id | 裁决 |",
            "|---|---|",
        ]
        out += [
            f"| `{e}` | {RULINGS.get(e, '**⚠️ 本脚本的 RULINGS 未记录此条裁决，请补。**')} |"
            for e in sorted(ruled)
        ]
        out += [
            "",
            "四组「技法 vs 角色」同名（`BASS_LINE`/`BASS`、`COUNTERPOINT`/`COUNTER_MELODY`、",
            "`ORNAMENT_FIGURE`/`ORNAMENT`、`FILL`/`FILL_TRANSITION`）是同一个设计问题的四个面。",
            "该原则本身已由 schema 固化：`segment_voice.role` 是单值必填，`techniques` 是数组，",
            "1 对 N 的不对称写死在结构里；裁决补上的是**判定顺序**与「同名不联动」。",
            "",
            "`OTHER` / `UNKNOWN` 两条裁决由 `src/annotation/consistency.py` 在一致性检查中执行，",
            "不修改任何 schema。",
            "",
            "---",
            "",
        ]

    out += table("角色 Roles", ROLES, terms)
    out += table("技法 Techniques", TECHNIQUES, terms)
    out += table("交接类型 Handoff Types", HANDOFF_TYPES, terms)

    uncovered = [e for e in THEME_VARIANTS + REASON_CODES if e not in terms]

    out += [
        "---",
        "",
        "## 备注",
        "",
        "- `UNKNOWN` 同时出现在 `TECHNIQUES` 与 `THEME_VARIANTS` 中。本表按任务范围"
        "（8 角色 + 18 技法 + 5 交接 = 31 条）收录，其条目服务于技法语境。",
        "- `AMBIGUOUS`（交接类型）与 `AMBIGUOUS_NONE`（角色）是两个不同枚举，勿混淆。",
        "- `notes/annotation_guideline.md` 已于 2026-08-12 与 `constants.py` 对齐"
        "（补 `INNER_VOICE`、换掉 4 个已废弃的技法枚举名、写入判定顺序），其角色定义可采信。",
        "",
        "## 尚未收录的枚举",
        "",
        f"以下 {len(uncovered)} 个枚举值在 `constants.py` 中存在，但本词表**没有任何定义**：",
        "",
    ]
    out += [f"- `{e}`" for e in uncovered]
    out += [
        "",
        "`REASON_CODES` 是 GPT teacher 输出判据、人工仲裁时也要读的编码，缺定义会直接影响",
        "标注一致性。补齐它们不在本次裁决范围内，另行处理。",
        "",
    ]

    path = ROOT / "GLOSSARY_REVIEW.md"
    path.write_text("\n".join(out), encoding="utf-8")
    print(
        f"Wrote {path}: {len(terms)} terms "
        f"({len(extracted)} extracted, {len(standard)} drafted-standard, "
        f"{len(ruled)} ruled, {len(decision)} need a project decision, "
        f"{len(undefined)} undefined; {len(uncovered)} enums not covered at all)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
