# 第一批人工标注说明

这份说明用于前三个 Hard Set 样本。目标不是追求一次标完，而是形成可复盘的人工标注闭环。

## 第一步：先标局部声部

不要一开始就决定谁是主旋律。先把可以听见或从 MIDI 看到的局部线条分开。

例子：

- `piano_upper_1`
- `piano_inner_1`
- `piano_lower_1`
- `violin_phrase_1`
- `flute_phrase_1`

同一个 Track 里可以有多个 Voice Stream。钢琴尤其要注意右手、内声部、左手可能在不同时间承担不同角色。

## 第二步：标技巧

先标出音乐写法或演奏形态。技巧是判断角色的证据，但不是角色本身。

常用技巧：

- `ARPEGGIO`
- `SCALE_RUN`
- `BASS_LINE`
- `LYRICAL_PHRASE`
- `FILL`
- `COUNTERPOINT`

如果不确定，先用 `UNKNOWN`，并在 notes 写明原因。

## 第三步：标音乐角色

对每个 Voice Stream 在当前 segment 里的功能做判断：

- `PRIMARY_MELODY`
- `COUNTER_MELODY`
- `ACCOMPANIMENT`
- `BASS`
- `ORNAMENT`
- `FILL_TRANSITION`
- `INNER_VOICE`
- `AMBIGUOUS_NONE`

不要只看最高音、最大声或最快的声部。琶音、音阶跑动、华彩和填充经常更高更亮，但未必是主旋律。

## 第四步：标主题

同一个主题即使移调、换乐器、节奏变形或增加装饰，也尽量保持同一个 `theme_id`。

例子：

- 第一次出现：`theme_A`
- 长笛演奏：`theme_A`
- 小提琴接过同一旋律：仍然是 `theme_A`

如果只是过门、填充、装饰，不一定需要主题编号。

## 第五步：标主旋律交接

当主旋律从一个声部转到另一个声部时，记录：

- `source_voice`
- `target_voice`
- `start_time`
- `handoff_type`
- `theme_id`
- `confidence`

handoff 类型：

- `DIRECT`：直接交给另一个声部；
- `OVERLAP`：两个声部有重叠；
- `CALL_RESPONSE`：问答式交接；
- `GRADUAL`：逐渐转移；
- `AMBIGUOUS`：边界不清。

## 第六步：允许歧义

允许：

- 两个声部共享主旋律；
- 多个合理候选；
- 没有明确主旋律；
- 标注员不确定。

遇到歧义时，不要硬凑唯一答案。请使用：

- `shared_primary`
- `candidate_roles`
- `no_unique_primary`
- `ambiguous`
- `role_confidence`
- `notes`

这些字段能保留复盘信息。

