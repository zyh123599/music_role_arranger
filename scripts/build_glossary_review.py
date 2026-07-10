#!/usr/bin/env python
"""Regenerate GLOSSARY_REVIEW.md from constants.py and locales/terms.json.

The table is generated rather than hand-written so the enum list can never
drift from the code. Provenance is derived, not asserted: an entry counts as
extracted only when a source document actually carries its definition.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.schemas.constants import HANDOFF_TYPES, ROLES, TECHNIQUES

UNDEFINED = "[?]"

# Where each definition came from. Roles were written in English in the
# guideline; handoff types were written in Chinese in the protocol.
ROLE_SOURCE = "notes/annotation_guideline.md"
HANDOFF_SOURCE = "notes/first_annotation_protocol.md"


def provenance(enum_id: str, entry: dict[str, str], group: str) -> str:
    if entry.get("zh_desc", UNDEFINED) == UNDEFINED:
        return "❓ **无权威定义** / no authoritative definition — 待人工补充"
    if group == "role":
        return f"✅ 定义提取自 `{ROLE_SOURCE}`（英文原文）；中文为译文"
    if group == "handoff":
        return f"✅ 定义提取自 `{HANDOFF_SOURCE}`（中文原文）；英文为译文"
    return "✅ extracted"


def table(title: str, enum_ids: list[str], terms: dict, group: str) -> list[str]:
    lines = [f"## {title}（{len(enum_ids)} 项）", ""]
    lines.append("| enum_id | 中文标签 | English label | 描述来源 / provenance |")
    lines.append("|---|---|---|---|")
    for enum_id in enum_ids:
        entry = terms.get(enum_id, {})
        lines.append(
            f"| `{enum_id}` | {entry.get('zh_label', '—')} | {entry.get('en_label', '—')} "
            f"| {provenance(enum_id, entry, group)} |"
        )
    lines.append("")
    defined = [e for e in enum_ids if terms.get(e, {}).get("zh_desc", UNDEFINED) != UNDEFINED]
    lines.append("### 已提取的定义")
    lines.append("")
    if not defined:
        lines.append("（本组无任何权威定义。）")
        lines.append("")
    for enum_id in defined:
        entry = terms[enum_id]
        lines.append(f"- **`{enum_id}`**")
        lines.append(f"  - zh: {entry['zh_desc']}")
        lines.append(f"  - en: {entry['en_desc']}")
    lines.append("")
    return lines


def main() -> int:
    terms = json.loads((ROOT / "locales/terms.json").read_text(encoding="utf-8"))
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
        "2. 5 个 JSON Schema 的枚举**不带任何 `description`**，因此描述文本只能从 notes 文档提取。",
        f"3. 全部 {len(terms)} 条术语中，**{len(undefined)} 条没有任何权威定义**，其描述填 `{UNDEFINED}`。",
        "   按任务要求，工具**未自行编造音乐学定义**，请人工补充。",
        "4. 唯一给出角色定义的 `notes/annotation_guideline.md` 自称 "
        "\"initial draft for Phase 0 ... should be revised\"，",
        "   且其技法列表使用了**已不存在的旧枚举名**（`REPEATED_PATTERN`、`ORNAMENTAL_FIGURE`、",
        "   `FILL_OR_TRANSITION`、`IMITATION_OR_COUNTERPOINT`）。审定角色定义时请一并确认其时效性。",
        "5. 枚举 ID 是数据层的一部分，**永不翻译**；本表只影响界面显示。",
        "",
        "## 待补充定义的条目",
        "",
        f"共 {len(undefined)} 条：",
        "",
    ]
    out += [f"- `{e}`" for e in sorted(undefined)]
    out += [
        "",
        "其中 `INNER_VOICE` 尤其值得注意：它是 8 个角色之一，却在全项目任何文档中都没有定义"
        "（`annotation_guideline.md` 的角色列表成文于该枚举加入之前）。",
        "",
        "---",
        "",
    ]

    out += table("角色 Roles", ROLES, terms, "role")
    out += table("技法 Techniques", TECHNIQUES, terms, "technique")
    out += table("交接类型 Handoff Types", HANDOFF_TYPES, terms, "handoff")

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
    print(f"Wrote {path} ({len(terms)} terms, {len(undefined)} awaiting definition)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
