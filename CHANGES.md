# 标注工具「中英双语 + 引导式」改造

分支：`feat/i18n-guided-ux`（10 个 commit，基线 commit `6048773`）
测试：**39 通过**（原有 14 全部保留通过 + 新增 25）

> 后续（2026-08-12，已合并进 `main`）：本文件 §六 列出的 8 条术语已由项目裁决，
> `notes/annotation_guideline.md` 同步对齐，测试增至 **50 通过**。详见 §七。

---

## 一、改了什么，为什么

### 1. i18n（显示层）

| 文件 | 说明 |
|---|---|
| `locales/zh.json`、`locales/en.json` | 189 条文案，key 集合完全一致 |
| `locales/terms.json` | 31 个枚举 → `{zh_label, en_label, zh_desc, en_desc}` |
| `src/ui/i18n.py` | `t(key, lang=None, **kwargs)`；缺 key 渲染为 `⟨key⟩` 而非静默兜底 |
| `src/ui/terms.py` | 枚举 → 双语标签/描述/tooltip |

语言态存 `st.session_state["lang"]`，切换控件在侧边栏顶部；刷新后靠 `lang`
query param 与仓库外的偏好文件恢复。

**红线遵守**：翻译只发生在显示层。枚举 ID 仍是 widget 的**值**，仅用
`format_func` 渲染；写入磁盘的 `role` / `techniques` / `handoff_type` /
`draft|review|final` 一律原样。界面显示 `琶音 (ARPEGGIO)`，磁盘上永远是
`ARPEGGIO`。测试 `test_option_label_always_exposes_the_enum_id` 与
`test_stored_annotation_contains_only_canonical_enum_ids` 守住这条线。

### 2. 术语与词表

`schemas/` 下 5 个 JSON Schema 的枚举**不带任何 `description`**，因此没有任何
定义能直接从 schema 提取。文档里实际可提取的只有：

- 角色 8 个中的 7 个 ← `notes/annotation_guideline.md`（英文原文）
- 交接 5 个全部 ← `notes/first_annotation_protocol.md`（中文原文）
- 技法 **0/18**（各文档只列举、不定义）

初版按「不要自行编造音乐学定义」把 19 条填为 `[?]`。**后经指示补齐全部 31 条
描述**，并为每条增加 `desc_source` 字段以保证来源可追溯，不让草稿伪装成权威定义：

| 来源 | 条数 | 含义 |
|---|---|---|
| `extracted:<文档>` | 12 | 原文见对应文件，可直接采信 |
| `drafted:standard-theory` | 11 | 通用乐理常识，工具起草待审 |
| `drafted:needs-project-decision` | 8 | **边界取决于本项目取舍，须人工裁决** |

需裁决的 8 条是 `BROKEN_CHORD`、`BASS_LINE`、`COUNTERPOINT`、`ORNAMENT_FIGURE`、
`FILL`、`INNER_VOICE`、`OTHER`、`UNKNOWN`。其中四条是同一个设计问题的四个面
（技法 `BASS_LINE`/`COUNTERPOINT`/`ORNAMENT_FIGURE`/`FILL` 与同名角色的分工），
草稿按「**技法描述写法、角色描述功能**」的原则起草，但该原则本身需要确认。

`GLOSSARY_REVIEW.md` 由 `scripts/build_glossary_review.py` 从 `constants.py` 与
`terms.json` 生成，枚举列表与来源标记均不会与代码漂移。测试
`test_extracted_definitions_really_appear_in_the_cited_document` 会**逐条回到所引
文档里核对原文**，因此一条工具起草的定义无法悄悄获得 `extracted:` 的来源标记
（已用变异验证：把 `ARPEGGIO` 谎标为 extracted，测试立即失败）。

### 3. 引导式流程

主界面由 tab 改为 **7 步向导**：选片段 → 听与看 → 声部流 → 标注片段 →
主题/交接 → 一致性检查 → 保存/提交。带进度条、上一步/下一步、任意跳步，
并对未完成的必做步骤给出具名提示（交接步为可选）。

**与建议步骤的偏离**：任务建议把「角色 → 技法 → 主题」拆成三步。
`role_annotation.schema.json` 的 `segment_voice` 要求
`[voice_id, track_id, role, role_confidence, techniques]` 在**同一个对象**上必填，
拆步会导致跨步维护半成品记录。故合并为第 4 步「标注片段」，内部按
时间窗 → 逐声部暂存 → 一次提交的顺序推进（已在计划中提出并获确认）。

- **首次引导**（4.2）：无历史标注时显示「快速上手」4 步图文，并加载只读示例。
- **空状态**（4.4）：`data/hard_set/annotations/` 缺失不再崩溃，改为引导文案 +
  一键创建目录。
- **上下文帮助**（4.3）：角色/技法/交接控件的 tooltip 来自 `terms.json`。
- **校验前置**（4.5）：直接复用 `src/annotation/consistency.py`（未修改），
  把它的 16 个 code 翻成双语人话 + 修复建议；原始 message 含具体 id，作为
  「技术详情」折叠展示、不翻译。

### 4. 降低操作摩擦

- **试听**（5.1）：SoundFont 探测顺序 `$MRA_SOUNDFONT` → 项目内
  `assets/soundfonts/TimGM6mb.sf2` → 常见 FluidR3_GM 路径。渲染结果按 MIDI 的
  sha256 缓存到**临时目录**（`/tmp/mra_render_cache/`），不入库。缺依赖时降级为
  安装提示，不阻塞标注。
- **默认值与记忆**（5.2）：标注者名与语言存在仓库外的
  `$XDG_CONFIG_HOME/music_role_arranger/ui_prefs.json`；低频字段收进 expander。
- **自动保存**（5.3）：`src/ui/autosave.py` 原地原子写，**只更新
  `annotation.updated_at`**，不碰 `version`、不写 `history/`。显式「保存新版本」
  才走 `save_annotation_versioned()`。若不这样，走完 7 步会把 version 顶到 8 并
  产生 7 个历史备份，污染版本语义。

### 5. 顺带修掉的两个真实缺陷

端到端走查（而非仅跑测试）暴露出：

1. **选择被重置**：自动保存在会话中途创建了 draft 文件，`Segment` 下拉框的
   选项列表随之改变；该控件当时没有 `key`，Streamlit 重建了它，选择跳回第一项
   （只读示例），标注者被踢出正在标的片段。→ 加稳定 `key`。
2. **`song_id` 分叉**：侧边栏「Segment ID」决定文件路径，元数据里另一个
   `song_id` 决定数据内容，二者会不一致。文件名是 `walkthrough_demo`，里面的
   `song_id` 却是 `new_song`，而 `load_note_events_for_song()` 按 `song_id` 找
   MIDI，会静默丢数据。→ 单一真源，`song_id` 只读派生。

两者均有回归测试，且经**变异验证**：撤掉任一修复，对应测试即失败。

---

## 二、新增第三方依赖

**零。** `streamlit 1.58.0`（含 `testing.v1.AppTest`）、`jsonschema 4.26.0`、
`pretty_midi`、`librosa` 均已在 `lead_inst` 环境；fluidsynth 是系统二进制，
先前已装。运行期不请求任何外网资源。

---

## 三、验收标准逐条自查

| # | 标准 | 结果 | 证据 |
|---|---|---|---|
| 1 | 切换语言即时生效，刷新后保持 | ✅ PASS | `test_app_runs_without_exception_in_each_language` 断言渲染标题等于对应 locale；另以全新 session（不设 `session_state`）启动，语言从偏好文件恢复为 `en` |
| 2 | 用内置示例走完向导，≤10 分钟存出第一份 draft | ✅ PASS | 脚本化驱动 13 步，**2.9 秒**完成并存出 schema 合法的 draft（步骤见下） |
| 3 | 全部测试通过（原 14 + 新增） | ✅ PASS | `pytest -q` → **39 passed**；单独跑原两套 → 14 passed |
| 4 | 导出产物与改造前 diff 为空（时间戳除外） | ✅ PASS | 改动前抓基线，改动后重跑 gold/gpt_assisted/silver，6 个文件逐一 `identical` |
| 5 | 断网环境下应用可完整运行 | ✅ PASS | 导入后封锁 `socket.connect`/`create_connection`/`getaddrinfo`，清空渲染缓存；app 在 zh/en 均正常启动，试听离线现渲染成功 |
| 6 | `GLOSSARY_REVIEW.md` 已生成，待审条目清晰标记 | ✅ PASS | 31 行对照表；12 条标 ✅ 提取自文档、11 条标 ✏️ 通用乐理待审、8 条标 ⚠️ 需项目裁决，并单列「需要你裁决的条目」 |
| — | 无残留硬编码用户可见字符串 | ✅ PASS | `scripts/check_ui_strings.py` → 0 违规；并以「植入违规」样例反向验证扫描器确实会报错 |

### 验收 #2 的实际操作步骤（PR 证据）

以 `en` 启动，未借助任何外部帮助：

1. 打开应用，停在第 1 步「Select segment」，默认加载只读示例。
2. 侧边栏 `Segment` → 选择 `<new draft>`。
3. 侧边栏 `Segment ID` → 输入 `walkthrough_demo`。
4. 侧边栏 `Annotator` → 输入 `reviewer`（下次自动记住）。
5. 跳到第 3 步「Voice streams」。
6. 点 `Add track` → 建立轨道 `piano`。
7. 点 `Add voice stream` → 建立声部 `piano_upper_1`。
8. 跳到第 4 步「Annotate」。
9. 设时间窗 0–4 秒，`Role = PRIMARY_MELODY`，`Techniques = LYRICAL_PHRASE`。
10. 点 `Stage this voice` → 暂存 1 个声部。
11. 点 `Commit as one segment` → 生成 `seg_0001`。
12. 跳到第 6 步「Consistency」→ 检查实时运行。
13. 第 7 步点 `Save new version` → 写出 draft。

产物：`song_id=walkthrough_demo`、`annotator=reviewer`、`status=draft`、
`version=1`、1 个 segment；磁盘上 `role` 为 `PRIMARY_MELODY`（枚举 ID，未翻译）。

复现：`python /path/to/walkthrough.py <输出路径>`（脚本在 scratchpad，未入库）。

---

## 四、红线自查

| 红线 | 状态 |
|---|---|
| 不改 4（实为 5）个 JSON Schema | ✅ `git diff --stat` 中 `schemas/` 无改动 |
| 不改导出格式/内容/枚举值 | ✅ 验收 #4 diff 为空；`constants.py` 未改 |
| 不改目录结构与文件命名 | ✅ 仅新增 `locales/`、`src/ui/*`、文档；无重命名、无移动 |
| 不改 draft/review/final 语义 | ✅ 自动保存不碰 `version`/`history`；状态值未翻译 |
| 保持 Streamlit，不引数据库 | ✅ |
| 新增第三方依赖 | ✅ 零新增 |
| 运行时不请求外网 | ✅ 验收 #5 |
| 原 14 个测试全部通过 | ✅ |

**说明**：任务描述称有 4 个 schema，实际仓库有 5 个
（多一个 R1 时期的 `schemas/roles.schema.json`）。5 个均未改动。

**说明**：项目原先不是 git 仓库。已按确认执行 `git init`，`.gitignore` 排除了
1.1GB 的 R1 checkpoint、`external/` 克隆、`outputs/` 与 `data/`（Animenz 衍生
片段授权未确认），仅保留测试依赖的 `data/examples/` 合成样例。

---

## 五、交付物清单

- 分支 `feat/i18n-guided-ux`，10 个单一目的 commit
- `locales/zh.json`、`locales/en.json`、`locales/terms.json`
- `GLOSSARY_REVIEW.md`（生成器：`scripts/build_glossary_review.py`）
- `tests/test_i18n_and_ui.py`（25 个新测试）
- `scripts/check_ui_strings.py`（残留字符串扫描）
- `CHANGES.md`（本文件）、`TODO.md`（范围外发现）

## 六、需要人工接手的事

`GLOSSARY_REVIEW.md` 中 **8 条术语的边界需要你裁决**（见该文件「需要你裁决的条目」
一节），另有 11 条通用乐理定义与全部 31 条中英译名为工具起草、待你审定。
这些是标注质量的前置条件。其余范围外发现见 `TODO.md`。

**§六已于 2026-08-12 落地，见下节。** 11 条通用乐理定义与 31 条译名仍待审定。

---

## 七、术语裁决（2026-08-12）

§六 的 8 条全部由项目裁决，`desc_source` 从 `drafted:needs-project-decision`
改为 `ruled:project-decision-2026-08-12`。

| enum | 裁决 |
|---|---|
| `BASS_LINE` / `COUNTERPOINT` / `ORNAMENT_FIGURE` / `FILL` | 技法只描述写法，功能判断归同名角色；**同名技法与角色不联动**，标一个不必标另一个 |
| `INNER_VOICE` | 定为**剩余类**：`COUNTER_MELODY` → `ACCOMPANIMENT` → 都不成立才用它 |
| `BROKEN_CHORD` | 与 `ARPEGGIO` 的主判据＝音型是否随每次和声原样反复；跨度 ≤ 八度为辅助判据；`ALBERTI_BASS` 优先 |
| `OTHER` | 「认得出但无对应标签」，**必须填备注** |
| `UNKNOWN` | 「看不出来」，在 techniques 数组中**必须独占** |

**为什么四组同名不必再争**：`segment_voice` 的 `role` 是单值必填、`techniques`
是数组，1 对 N 的不对称已由 schema 写死。裁决补的是判定顺序与「不联动」，不是
原则本身。

### 落地方式

- `locales/terms.json`：8 条描述改写为裁决后的表述，中英同步。
- `src/annotation/consistency.py`：新增两条**警告**（非 error，不阻断存草稿）
  `TECHNIQUE_OTHER_WITHOUT_NOTES`、`TECHNIQUE_UNKNOWN_NOT_EXCLUSIVE`；
  zh/en 文案齐备。**未改动任何 schema**。
- `notes/annotation_guideline.md`：补 `INNER_VOICE`（原缺）、换掉 4 个已废弃的
  技法枚举名（`REPEATED_PATTERN`、`ORNAMENTAL_FIGURE`、`FILL_OR_TRANSITION`、
  `IMITATION_OR_COUNTERPOINT`）、删掉不存在的 `LEAD`、写入判定顺序。
- `scripts/build_glossary_review.py`：新增 `ruled:` 来源与「已裁决的条目」段；
  `RULINGS` 未记录某条已裁决术语时会在表里显式报缺，不静默略过。

### 新增 11 个测试（39 → 50）

锁住裁决不被悄悄回退，并已逐条做变异验证：

- `test_the_eight_ruled_terms_stay_ruled` — 把 `UNKNOWN` 改回
  `needs-project-decision`，测试立即失败。
- `test_guideline_technique_list_matches_the_enum` — 把 `ORNAMENT_FIGURE` 写回
  `ORNAMENTAL_FIGURE`，测试立即失败（这正是文档上次过期的方式）。
- 其余覆盖：措辞不得留「需项目裁定」残句、四组同名必须写明不联动、
  `RULINGS` 必须覆盖全部已裁决条目、两条一致性规则的正反例
  （含纯空白备注不算数）、两条规则必须是 warning 而非 error。

### 顺带查出的覆盖缺口

词表的「31 条」只覆盖 `ROLES` + `TECHNIQUES` + `HANDOFF_TYPES`。
`THEME_VARIANTS` 缺 4 条、`REASON_CODES` 全部 10 条无定义，共 14 个枚举值没有
任何解释。生成器现在会在 `GLOSSARY_REVIEW.md` 末尾列出该缺口。不在本次范围，
已记入 `TODO.md`。
