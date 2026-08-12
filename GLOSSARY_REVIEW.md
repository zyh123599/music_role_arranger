# 术语对照表（待人工审定） / Glossary Review

本文件由 `scripts/build_glossary_review.py` 从 `src/schemas/constants.py` 与
`locales/terms.json` 生成，请勿手工编辑表格。

## 审定须知

1. **所有中英标签均为工具起草，审定前一律视为草稿。**
2. 5 个 JSON Schema 的枚举**不带任何 `description`**，因此没有任何定义能直接从
   schema 提取。下表的来源标记区分这些情况：

   - ✅ **定义提取自项目文档**（12 条）：原文见对应文件，可直接采信。
   - ✏️ **工具起草，通用乐理**（11 条）：属音乐学常识，但仍需你确认
     其表述符合本项目的标注口径。
   - 🔒 **项目已裁决**（8 条）：边界曾需拍板，现已由项目决定并落库，见下节。

3. 枚举 ID 是数据层的一部分，**永不翻译**；本表只影响界面显示。

## 🔒 已裁决的条目

共 8 条。裁决已写入 `locales/terms.json` 的描述本身，并由 `desc_source` 标记为不可退回；
下表只是可读摘要，权威表述以定义全文为准。

| enum_id | 裁决 |
|---|---|
| `BASS_LINE` | 技法只描述写法，功能判断归角色 `BASS`；**同名技法与角色不联动**，标一个不必标另一个。 |
| `BROKEN_CHORD` | 与 `ARPEGGIO` 的主判据＝**音型是否随每次和声原样反复**（可由 MIDI 特征复算），跨度 ≤ 八度为辅助判据。 |
| `COUNTERPOINT` | 技法只描述写法，功能判断归角色 `COUNTER_MELODY`；同名不联动（`PRIMARY_MELODY` 声部也可带此技法）。 |
| `FILL` | 技法只描述写法，功能判断归角色 `FILL_TRANSITION`；同名不联动。 |
| `INNER_VOICE` | 定为**剩余类**。判定顺序：`COUNTER_MELODY` → `ACCOMPANIMENT` → 都不成立才用 `INNER_VOICE`。 |
| `ORNAMENT_FIGURE` | 技法只描述写法，功能判断归角色 `ORNAMENT`；同名不联动。 |
| `OTHER` | 确认为「认得出但无对应标签」，且**必须填写备注**说明是什么写法（`TECHNIQUE_OTHER_WITHOUT_NOTES`）。 |
| `UNKNOWN` | 确认为「看不出来」，且在 techniques 数组中**必须独占**（`TECHNIQUE_UNKNOWN_NOT_EXCLUSIVE`）。 |

四组「技法 vs 角色」同名（`BASS_LINE`/`BASS`、`COUNTERPOINT`/`COUNTER_MELODY`、
`ORNAMENT_FIGURE`/`ORNAMENT`、`FILL`/`FILL_TRANSITION`）是同一个设计问题的四个面。
该原则本身已由 schema 固化：`segment_voice.role` 是单值必填，`techniques` 是数组，
1 对 N 的不对称写死在结构里；裁决补上的是**判定顺序**与「同名不联动」。

`OTHER` / `UNKNOWN` 两条裁决由 `src/annotation/consistency.py` 在一致性检查中执行，
不修改任何 schema。

---

## 角色 Roles（8 项）

| enum_id | 中文标签 | English label | 描述来源 / provenance |
|---|---|---|---|
| `PRIMARY_MELODY` | 主旋律 | Primary Melody | ✅ 定义提取自 `notes/annotation_guideline.md` |
| `COUNTER_MELODY` | 副旋律 | Counter Melody | ✅ 定义提取自 `notes/annotation_guideline.md` |
| `ACCOMPANIMENT` | 伴奏 | Accompaniment | ✅ 定义提取自 `notes/annotation_guideline.md` |
| `BASS` | 低音 | Bass | ✅ 定义提取自 `notes/annotation_guideline.md` |
| `ORNAMENT` | 装饰音 | Ornament | ✅ 定义提取自 `notes/annotation_guideline.md` |
| `FILL_TRANSITION` | 填充 / 过渡 | Fill or Transition | ✅ 定义提取自 `notes/annotation_guideline.md` |
| `INNER_VOICE` | 内声部 | Inner Voice | 🔒 **项目已裁决**（`project-decision-2026-08-12`） |
| `AMBIGUOUS_NONE` | 歧义 / 无主旋律 | Ambiguous or None | ✅ 定义提取自 `notes/annotation_guideline.md` |

### 定义全文

- **`PRIMARY_MELODY`** — ✅ 定义提取自 `notes/annotation_guideline.md`
  - zh: 当前的核心旋律，或承载主题的声部线条。
  - en: current core melody or theme-bearing stream.
- **`COUNTER_MELODY`** — ✅ 定义提取自 `notes/annotation_guideline.md`
  - zh: 独立的次要旋律、应答句或对位线条。
  - en: independent secondary melody, response, or counterpoint.
- **`ACCOMPANIMENT`** — ✅ 定义提取自 `notes/annotation_guideline.md`
  - zh: 和声性或节奏性的支撑。
  - en: harmonic or rhythmic support.
- **`BASS`** — ✅ 定义提取自 `notes/annotation_guideline.md`
  - zh: 低音基础，或根音走向的线条。
  - en: bass foundation or root-motion line.
- **`ORNAMENT`** — ✅ 定义提取自 `notes/annotation_guideline.md`
  - zh: 装饰、华彩，或短小而突出的修饰音型。
  - en: ornament, flourish, or short salient decorative figure.
- **`FILL_TRANSITION`** — ✅ 定义提取自 `notes/annotation_guideline.md`
  - zh: 填充、跑动、过渡或连接性的音型。
  - en: fill, run, transition, or connective gesture.
- **`INNER_VOICE`** — 🔒 **项目已裁决**（`project-decision-2026-08-12`）
  - zh: 在音区上位于最高声部与低音声部之间的声部流。本项目将它定为剩余类，按顺序判断：① 有独立、可唱的旋律轮廓 → COUNTER_MELODY；② 纯和声或节奏性支撑 → ACCOMPANIMENT；③ 两者都不成立，才标 INNER_VOICE。
  - en: A voice stream lying in register between the top voice and the bass. This project treats it as a residual category, decided in order: (1) an independent, singable melodic contour makes it COUNTER_MELODY; (2) purely harmonic or rhythmic support makes it ACCOMPANIMENT; (3) only when neither holds is it INNER_VOICE.
- **`AMBIGUOUS_NONE`** — ✅ 定义提取自 `notes/annotation_guideline.md`
  - zh: 共享的、有歧义的，或不存在唯一主旋律。
  - en: shared, ambiguous, or no unique primary melody.

## 技法 Techniques（18 项）

| enum_id | 中文标签 | English label | 描述来源 / provenance |
|---|---|---|---|
| `LYRICAL_PHRASE` | 歌唱性乐句 | Lyrical Phrase | ✏️ 工具起草（通用乐理）**待审** |
| `ARPEGGIO` | 琶音 | Arpeggio | ✏️ 工具起草（通用乐理）**待审** |
| `BROKEN_CHORD` | 分解和弦 | Broken Chord | 🔒 **项目已裁决**（`project-decision-2026-08-12`） |
| `BLOCK_CHORD` | 柱式和弦 | Block Chord | ✏️ 工具起草（通用乐理）**待审** |
| `ALBERTI_BASS` | 阿尔贝蒂低音 | Alberti Bass | ✏️ 工具起草（通用乐理）**待审** |
| `SCALE_RUN` | 音阶跑动 | Scale Run | ✏️ 工具起草（通用乐理）**待审** |
| `CHROMATIC_RUN` | 半音跑动 | Chromatic Run | ✏️ 工具起草（通用乐理）**待审** |
| `OCTAVE_DOUBLING` | 八度加厚 | Octave Doubling | ✏️ 工具起草（通用乐理）**待审** |
| `REPEATED_NOTE` | 同音反复 | Repeated Note | ✏️ 工具起草（通用乐理）**待审** |
| `PEDAL_TONE` | 持续音 | Pedal Tone | ✏️ 工具起草（通用乐理）**待审** |
| `BASS_LINE` | 低音线条 | Bass Line | 🔒 **项目已裁决**（`project-decision-2026-08-12`） |
| `COUNTERPOINT` | 对位 | Counterpoint | 🔒 **项目已裁决**（`project-decision-2026-08-12`） |
| `ORNAMENT_FIGURE` | 装饰音型 | Ornament Figure | 🔒 **项目已裁决**（`project-decision-2026-08-12`） |
| `FILL` | 填充 | Fill | 🔒 **项目已裁决**（`project-decision-2026-08-12`） |
| `CADENTIAL_FIGURE` | 终止式音型 | Cadential Figure | ✏️ 工具起草（通用乐理）**待审** |
| `TREMOLO` | 震音 | Tremolo | ✏️ 工具起草（通用乐理）**待审** |
| `OTHER` | 其他 | Other | 🔒 **项目已裁决**（`project-decision-2026-08-12`） |
| `UNKNOWN` | 未知 | Unknown | 🔒 **项目已裁决**（`project-decision-2026-08-12`） |

### 定义全文

- **`LYRICAL_PHRASE`** — ✏️ 工具起草（通用乐理）**待审**
  - zh: 可以唱出来的连贯乐句：音符时值较长、以级进为主、有清晰的乐句呼吸。它是判断主旋律的证据，但不等于主旋律。
  - en: A singable, connected phrase: longer note values, mostly stepwise motion, clear phrase breathing. Evidence for PRIMARY_MELODY, never proof of it.
- **`ARPEGGIO`** — ✏️ 工具起草（通用乐理）**待审**
  - zh: 和弦音依次奏出而非同时奏出，通常沿一个方向、跨越较宽音区连续展开。
  - en: The notes of a chord sounded one after another rather than together, usually sweeping in one direction across a wide register.
- **`BROKEN_CHORD`** — 🔒 **项目已裁决**（`project-decision-2026-08-12`）
  - zh: 和弦音在时间上被拆开演奏。与 ARPEGGIO 的分界以「音型是否随每次和声更替而原样反复」为主判据，音区跨度（不超过一个八度）为辅助判据；单向连续展开、跨度超过一个八度且不逐和声反复的，标 ARPEGGIO。能认出更具体的 ALBERTI_BASS 时优先标后者。
  - en: Chord tones played apart in time. The boundary against ARPEGGIO is decided primarily by whether the figure repeats unchanged under each successive harmony, with register span (one octave or less) as a secondary cue; a figure unfolding continuously in one direction, spanning more than an octave and not repeating per harmony is ARPEGGIO. Prefer the more specific ALBERTI_BASS where it applies.
- **`BLOCK_CHORD`** — ✏️ 工具起草（通用乐理）**待审**
  - zh: 三个或以上的音同时发声，构成纵向和声。
  - en: Three or more notes attacked simultaneously as a vertical harmony.
- **`ALBERTI_BASS`** — ✏️ 工具起草（通用乐理）**待审**
  - zh: 一种特定的分解和弦伴奏音型，按「低—高—中—高」的次序反复。
  - en: A specific broken-chord accompaniment figure repeating the order low, high, middle, high.
- **`SCALE_RUN`** — ✏️ 工具起草（通用乐理）**待审**
  - zh: 快速、以级进为主、沿单一方向穿过音阶的走句。
  - en: A fast, mostly stepwise passage running through a scale in one direction.
- **`CHROMATIC_RUN`** — ✏️ 工具起草（通用乐理）**待审**
  - zh: 以半音为主要音程的走句。
  - en: A run moving predominantly by semitones.
- **`OCTAVE_DOUBLING`** — ✏️ 工具起草（通用乐理）**待审**
  - zh: 同一条线条在八度上被平行加厚：它只增加厚度，不构成一个独立声部。
  - en: The same line reinforced in parallel octaves: it thickens the line rather than adding an independent voice.
- **`REPEATED_NOTE`** — ✏️ 工具起草（通用乐理）**待审**
  - zh: 同一音高上的连续反复击奏。
  - en: Consecutive attacks on the same pitch.
- **`PEDAL_TONE`** — ✏️ 工具起草（通用乐理）**待审**
  - zh: 一个持续或反复重击的音，其周围的和声不断变化。它不限于低音声部。
  - en: A pitch sustained or repeatedly re-struck while the harmony around it changes. It is not restricted to the bass.
- **`BASS_LINE`** — 🔒 **项目已裁决**（`project-decision-2026-08-12`）
  - zh: 最低声部中具有旋律轮廓的线条，勾勒和声根音与低音走向。它只描述写法，功能判断由角色 BASS 承担。技法与同名角色不联动：标了 BASS_LINE 不必同时标 BASS，反之亦然。
  - en: A melodically shaped lowest line outlining harmonic roots and bass motion. It describes the writing only; the functional call is carried by the BASS role. A technique and its same-named role are not linked: labelling BASS_LINE does not require labelling BASS, nor the reverse.
- **`COUNTERPOINT`** — 🔒 **项目已裁决**（`project-decision-2026-08-12`）
  - zh: 两条或以上在节奏与旋律上相互独立的线条同时进行。它只描述写法，功能判断由角色 COUNTER_MELODY 承担。技法与同名角色不联动：一个 role 为 PRIMARY_MELODY 的声部同样可以带 COUNTERPOINT 技法。
  - en: Two or more lines sounding together while staying rhythmically and melodically independent. It describes the writing only; the functional call is carried by the COUNTER_MELODY role. A technique and its same-named role are not linked: a voice whose role is PRIMARY_MELODY may still carry the COUNTERPOINT technique.
- **`ORNAMENT_FIGURE`** — 🔒 **项目已裁决**（`project-decision-2026-08-12`）
  - zh: 依附于结构音的短小装饰音型，如颤音、波音、回音、倚音。它只描述写法，功能判断由角色 ORNAMENT 承担。技法与同名角色不联动：标了 ORNAMENT_FIGURE 不必同时标 ORNAMENT，反之亦然。
  - en: A short decorative figure attached to a structural note: trill, mordent, turn, grace notes. It describes the writing only; the functional call is carried by the ORNAMENT role. A technique and its same-named role are not linked: labelling ORNAMENT_FIGURE does not require labelling ORNAMENT, nor the reverse.
- **`FILL`** — 🔒 **项目已裁决**（`project-decision-2026-08-12`）
  - zh: 在主线条休止的空隙里填入的短小音型，常出现在乐句末尾。它只描述写法，功能判断由角色 FILL_TRANSITION 承担。技法与同名角色不联动：标了 FILL 不必同时标 FILL_TRANSITION，反之亦然。
  - en: A short gesture filling a gap where the main line rests, typically at the end of a phrase. It describes the writing only; the functional call is carried by the FILL_TRANSITION role. A technique and its same-named role are not linked: labelling FILL does not require labelling FILL_TRANSITION, nor the reverse.
- **`CADENTIAL_FIGURE`** — ✏️ 工具起草（通用乐理）**待审**
  - zh: 标示终止式、用于收束乐句的程式化音型。
  - en: A stereotyped figure that marks a cadence and closes a phrase.
- **`TREMOLO`** — ✏️ 工具起草（通用乐理）**待审**
  - zh: 单音的快速反复，或两音之间的快速交替，制造持续震颤的音响。
  - en: Rapid reiteration of a single note, or rapid alternation between two notes, producing a sustained shimmer.
- **`OTHER`** — 🔒 **项目已裁决**（`project-decision-2026-08-12`）
  - zh: 可以明确辨认、但本表任何一项都不覆盖的写法。与 UNKNOWN 的区别：OTHER 是「认得出，但没有对应标签」。选了 OTHER 必须在备注里写明是什么写法，否则它与 UNKNOWN 无从区分，日后扩充枚举时也无法回溯。
  - en: A technique you can clearly identify but which no label in this list covers. Unlike UNKNOWN, OTHER means "recognised, but unlisted". Choosing OTHER requires describing the technique in the notes; without that it cannot be told apart from UNKNOWN and cannot be revisited when the enum is extended.
- **`UNKNOWN`** — 🔒 **项目已裁决**（`project-decision-2026-08-12`）
  - zh: 无法判断写法时的默认值。与 OTHER 的区别：UNKNOWN 是「看不出来」。UNKNOWN 在技法列表中必须独占：选了它就不能再同时选其他技法。
  - en: The default when the technique cannot be determined. Unlike OTHER, UNKNOWN means "could not tell". UNKNOWN must stand alone in the technique list: once selected, no other technique may be selected alongside it.

## 交接类型 Handoff Types（5 项）

| enum_id | 中文标签 | English label | 描述来源 / provenance |
|---|---|---|---|
| `DIRECT` | 直接交接 | Direct | ✅ 定义提取自 `notes/first_annotation_protocol.md` |
| `OVERLAP` | 重叠交接 | Overlap | ✅ 定义提取自 `notes/first_annotation_protocol.md` |
| `CALL_RESPONSE` | 问答式 | Call and Response | ✅ 定义提取自 `notes/first_annotation_protocol.md` |
| `GRADUAL` | 渐变交接 | Gradual | ✅ 定义提取自 `notes/first_annotation_protocol.md` |
| `AMBIGUOUS` | 边界不清 | Ambiguous | ✅ 定义提取自 `notes/first_annotation_protocol.md` |

### 定义全文

- **`DIRECT`** — ✅ 定义提取自 `notes/first_annotation_protocol.md`
  - zh: 直接交给另一个声部。
  - en: handed directly to another voice.
- **`OVERLAP`** — ✅ 定义提取自 `notes/first_annotation_protocol.md`
  - zh: 两个声部有重叠。
  - en: the two voices overlap.
- **`CALL_RESPONSE`** — ✅ 定义提取自 `notes/first_annotation_protocol.md`
  - zh: 问答式交接。
  - en: call-and-response handoff.
- **`GRADUAL`** — ✅ 定义提取自 `notes/first_annotation_protocol.md`
  - zh: 逐渐转移。
  - en: gradual transfer.
- **`AMBIGUOUS`** — ✅ 定义提取自 `notes/first_annotation_protocol.md`
  - zh: 边界不清。
  - en: the boundary is unclear.

---

## 备注

- `UNKNOWN` 同时出现在 `TECHNIQUES` 与 `THEME_VARIANTS` 中。本表按任务范围（8 角色 + 18 技法 + 5 交接 = 31 条）收录，其条目服务于技法语境。
- `AMBIGUOUS`（交接类型）与 `AMBIGUOUS_NONE`（角色）是两个不同枚举，勿混淆。
- `notes/annotation_guideline.md` 已于 2026-08-12 与 `constants.py` 对齐（补 `INNER_VOICE`、换掉 4 个已废弃的技法枚举名、写入判定顺序），其角色定义可采信。

## 尚未收录的枚举

以下 14 个枚举值在 `constants.py` 中存在，但本词表**没有任何定义**：

- `ORIGINAL`
- `TRANSPOSED`
- `RHYTHMIC_VARIATION`
- `ORNAMENTED_VARIATION`
- `THEME_CONTINUITY`
- `PHRASE_INDEPENDENCE`
- `ARPEGGIO_AS_ACCOMPANIMENT`
- `REGISTER_CROSSING_NOT_MELODY`
- `STRONG_BEAT_SALIENCE`
- `COUNTERMELODY_PRESENT`
- `NO_UNIQUE_PRIMARY`
- `SHARED_PRIMARY`
- `LOW_CONFIDENCE`
- `HUMAN_REVIEW_REQUIRED`

`REASON_CODES` 是 GPT teacher 输出判据、人工仲裁时也要读的编码，缺定义会直接影响
标注一致性。补齐它们不在本次裁决范围内，另行处理。
