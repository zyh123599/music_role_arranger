# 术语对照表（待人工审定） / Glossary Review

本文件由 `scripts/build_glossary_review.py` 从 `src/schemas/constants.py` 与
`locales/terms.json` 生成，请勿手工编辑表格。

## 审定须知

1. **所有中英标签均为工具起草，审定前一律视为草稿。**
2. 5 个 JSON Schema 的枚举**不带任何 `description`**，因此描述文本只能从 notes 文档提取。
3. 全部 31 条术语中，**19 条没有任何权威定义**，其描述填 `[?]`。
   按任务要求，工具**未自行编造音乐学定义**，请人工补充。
4. 唯一给出角色定义的 `notes/annotation_guideline.md` 自称 "initial draft for Phase 0 ... should be revised"，
   且其技法列表使用了**已不存在的旧枚举名**（`REPEATED_PATTERN`、`ORNAMENTAL_FIGURE`、
   `FILL_OR_TRANSITION`、`IMITATION_OR_COUNTERPOINT`）。审定角色定义时请一并确认其时效性。
5. 枚举 ID 是数据层的一部分，**永不翻译**；本表只影响界面显示。

## 待补充定义的条目

共 19 条：

- `ALBERTI_BASS`
- `ARPEGGIO`
- `BASS_LINE`
- `BLOCK_CHORD`
- `BROKEN_CHORD`
- `CADENTIAL_FIGURE`
- `CHROMATIC_RUN`
- `COUNTERPOINT`
- `FILL`
- `INNER_VOICE`
- `LYRICAL_PHRASE`
- `OCTAVE_DOUBLING`
- `ORNAMENT_FIGURE`
- `OTHER`
- `PEDAL_TONE`
- `REPEATED_NOTE`
- `SCALE_RUN`
- `TREMOLO`
- `UNKNOWN`

其中 `INNER_VOICE` 尤其值得注意：它是 8 个角色之一，却在全项目任何文档中都没有定义（`annotation_guideline.md` 的角色列表成文于该枚举加入之前）。

---

## 角色 Roles（8 项）

| enum_id | 中文标签 | English label | 描述来源 / provenance |
|---|---|---|---|
| `PRIMARY_MELODY` | 主旋律 | Primary Melody | ✅ 定义提取自 `notes/annotation_guideline.md`（英文原文）；中文为译文 |
| `COUNTER_MELODY` | 副旋律 | Counter Melody | ✅ 定义提取自 `notes/annotation_guideline.md`（英文原文）；中文为译文 |
| `ACCOMPANIMENT` | 伴奏 | Accompaniment | ✅ 定义提取自 `notes/annotation_guideline.md`（英文原文）；中文为译文 |
| `BASS` | 低音 | Bass | ✅ 定义提取自 `notes/annotation_guideline.md`（英文原文）；中文为译文 |
| `ORNAMENT` | 装饰音 | Ornament | ✅ 定义提取自 `notes/annotation_guideline.md`（英文原文）；中文为译文 |
| `FILL_TRANSITION` | 填充 / 过渡 | Fill or Transition | ✅ 定义提取自 `notes/annotation_guideline.md`（英文原文）；中文为译文 |
| `INNER_VOICE` | 内声部 | Inner Voice | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `AMBIGUOUS_NONE` | 歧义 / 无主旋律 | Ambiguous or None | ✅ 定义提取自 `notes/annotation_guideline.md`（英文原文）；中文为译文 |

### 已提取的定义

- **`PRIMARY_MELODY`**
  - zh: 当前的核心旋律，或承载主题的声部线条。
  - en: current core melody or theme-bearing stream.
- **`COUNTER_MELODY`**
  - zh: 独立的次要旋律、应答句或对位线条。
  - en: independent secondary melody, response, or counterpoint.
- **`ACCOMPANIMENT`**
  - zh: 和声性或节奏性的支撑。
  - en: harmonic or rhythmic support.
- **`BASS`**
  - zh: 低音基础，或根音走向的线条。
  - en: bass foundation or root-motion line.
- **`ORNAMENT`**
  - zh: 装饰、华彩，或短小而突出的修饰音型。
  - en: ornament, flourish, or short salient decorative figure.
- **`FILL_TRANSITION`**
  - zh: 填充、跑动、过渡或连接性的音型。
  - en: fill, run, transition, or connective gesture.
- **`AMBIGUOUS_NONE`**
  - zh: 共享的、有歧义的，或不存在唯一主旋律。
  - en: shared, ambiguous, or no unique primary melody.

## 技法 Techniques（18 项）

| enum_id | 中文标签 | English label | 描述来源 / provenance |
|---|---|---|---|
| `LYRICAL_PHRASE` | 歌唱性乐句 | Lyrical Phrase | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `ARPEGGIO` | 琶音 | Arpeggio | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `BROKEN_CHORD` | 分解和弦 | Broken Chord | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `BLOCK_CHORD` | 柱式和弦 | Block Chord | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `ALBERTI_BASS` | 阿尔贝蒂低音 | Alberti Bass | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `SCALE_RUN` | 音阶跑动 | Scale Run | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `CHROMATIC_RUN` | 半音跑动 | Chromatic Run | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `OCTAVE_DOUBLING` | 八度加厚 | Octave Doubling | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `REPEATED_NOTE` | 同音反复 | Repeated Note | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `PEDAL_TONE` | 持续音 | Pedal Tone | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `BASS_LINE` | 低音线条 | Bass Line | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `COUNTERPOINT` | 对位 | Counterpoint | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `ORNAMENT_FIGURE` | 装饰音型 | Ornament Figure | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `FILL` | 填充 | Fill | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `CADENTIAL_FIGURE` | 终止式音型 | Cadential Figure | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `TREMOLO` | 震音 | Tremolo | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `OTHER` | 其他 | Other | ❓ **无权威定义** / no authoritative definition — 待人工补充 |
| `UNKNOWN` | 未知 | Unknown | ❓ **无权威定义** / no authoritative definition — 待人工补充 |

### 已提取的定义

（本组无任何权威定义。）


## 交接类型 Handoff Types（5 项）

| enum_id | 中文标签 | English label | 描述来源 / provenance |
|---|---|---|---|
| `DIRECT` | 直接交接 | Direct | ✅ 定义提取自 `notes/first_annotation_protocol.md`（中文原文）；英文为译文 |
| `OVERLAP` | 重叠交接 | Overlap | ✅ 定义提取自 `notes/first_annotation_protocol.md`（中文原文）；英文为译文 |
| `CALL_RESPONSE` | 问答式 | Call and Response | ✅ 定义提取自 `notes/first_annotation_protocol.md`（中文原文）；英文为译文 |
| `GRADUAL` | 渐变交接 | Gradual | ✅ 定义提取自 `notes/first_annotation_protocol.md`（中文原文）；英文为译文 |
| `AMBIGUOUS` | 边界不清 | Ambiguous | ✅ 定义提取自 `notes/first_annotation_protocol.md`（中文原文）；英文为译文 |

### 已提取的定义

- **`DIRECT`**
  - zh: 直接交给另一个声部。
  - en: handed directly to another voice.
- **`OVERLAP`**
  - zh: 两个声部有重叠。
  - en: the two voices overlap.
- **`CALL_RESPONSE`**
  - zh: 问答式交接。
  - en: call-and-response handoff.
- **`GRADUAL`**
  - zh: 逐渐转移。
  - en: gradual transfer.
- **`AMBIGUOUS`**
  - zh: 边界不清。
  - en: the boundary is unclear.

---

## 备注

- `UNKNOWN` 同时出现在 `TECHNIQUES` 与 `THEME_VARIANTS` 中。本表按任务范围（8 角色 + 18 技法 + 5 交接 = 31 条）收录，其条目服务于技法语境。
- `AMBIGUOUS`（交接类型）与 `AMBIGUOUS_NONE`（角色）是两个不同枚举，勿混淆。
