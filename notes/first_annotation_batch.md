# 第一批真实样本状态

## 2026-07-07 当前状态：三段已导入，等待人工标注

样本文件已就绪，本文档其余部分的"待放置文件"说明仅作历史记录保留。

已导入的三个片段（均为配对 `_melody` + `_accomp` 合并的双轨 MIDI，
用 `scripts/build_paired_segment_midi.py` 生成，轨道拆分仅作弱先验）：

| song_id | 来源 | 原曲窗口 | 音符数 |
|---|---|---|---|
| `hard_001_piano_register_crossing` | Melissa（钢之炼金术师 OP1） | 270-290s | 324 |
| `hard_002_arpeggio_or_scale_run` | 一番の宝物（Angel Beats!） | 320-340s | 56 |
| `hard_003_instrument_handoff` | 为美好的世界献上祝福 OST 组曲 | 340-360s | 241 |

每个片段在 `data/hard_set/` 下已有：

- `midi/<song_id>/<song_id>.mid`（双轨：melody / accomp，时间从 0 开始）；
- `note_events/<song_id>/` 下的 note events 和 music_analysis JSON；
- `audio/<song_id>/<song_id>.preview.wav`（fluidsynth + TimGM6mb 渲染，已验证非静音）；
- `manifests/<song_id>.midi_manifest.json`；
- 合并报告：`raw/inbox/<song_id>.merge_report.json`。

批次汇总 manifest：`data/hard_set/manifests/first_batch.json`，
状态 `ingested_awaiting_annotation`。

环境与工具已就绪：

- `lead_inst` 环境已装 `fluidsynth 2.5.1`；
  项目 SoundFont：`assets/soundfonts/TimGM6mb.sf2`
  （FluidR3_GM 各下载源均不可达，暂用此兜底，可后续替换）。
- Top 10 候选片段的试听 WAV 在
  `outputs/phase1_annotation/animenz_candidate_audio/`。
- 标注入口：`conda run -n lead_inst streamlit run apps/annotation_app.py`
  （端口 8501）。

建议标注顺序：先标 `hard_002`（56 音符最简单，用它压力测试 schema 和
标注 app），再标 `hard_001` 和 `hard_003`。

注意：

- 尚无任何人工标注；三段是"已导入的输入"，不是标签。
- license 记录为 research use only，公开发布前需确认授权。
- hard_003 的"instrument handoff"在纯钢琴语境下按声部/音区间交接标注，
  用 `handoff_type` 和 `theme_id` 记录。

---

# 以下为历史记录：第一批真实样本待放置说明（2026-06-20/21）

当前检查目录：

```text
data/hard_set/raw/
data/hard_set/audio/
data/examples/
```

此前检查时，项目内 `data/hard_set/raw/` 和 `data/hard_set/audio/` 没有
用户新放入的真实样本；`data/examples/` 只有 synthetic smoke test，不能当作
真实音乐数据。

2026-06-21 进一步确认，已有本地 Animenz processed MIDI 目录：

```text
/mnt/sdb/gm/zyh/music/data/animenz_processed/
```

该目录已完成自动盘点和困难片段筛选：

- 404 个 MIDI；
- 404 个成功解析；
- 11,403 个候选窗口；
- Top 10 manifest：
  `data/hard_set/manifests/animenz_first_batch_candidates.json`。

这些候选片段可以作为第一批人工标注入口，但不能直接视为 Gold 数据。

## 请优先准备三类样本

### 1. 钢琴内部多声部和左手跨音区

推荐输入：

- MIDI；
- 分手或分声部钢琴 MIDI；
- 用户有权使用的钢琴音频；
- 如果有 stems，优先放 stems。

目标：

- 标出 `piano_upper_1`、`piano_inner_1`、`piano_lower_1` 等局部声部；
- 标记左手或伴奏跨到高音区但仍不是主旋律的片段；
- 使用 `temporary_register_crossing`。

### 2. 琶音或音阶跑动穿越主旋律音区

推荐输入：

- MIDI；
- 分轨音频；
- 用户有权使用的作品片段。

目标：

- 区分 `ARPEGGIO`、`BROKEN_CHORD`、`SCALE_RUN`、`FILL`；
- 不要因为跑动更高或更快就直接标为 `PRIMARY_MELODY`。

### 3. 跨乐器主旋律交接

推荐输入：

- 多轨 MIDI；
- stems；
- 用户有权使用的室内乐、管弦乐、流行歌曲片段。

目标：

- 标出 source voice 和 target voice；
- 记录 `handoff_type`；
- 同一主题换乐器时保持同一个 `theme_id`。

## 放置位置

可以把原始文件放到：

```text
data/hard_set/raw/inbox/
```

支持：

- `.mid`
- `.midi`
- `.wav`
- `.mp3`
- `.flac`
- `.mp4`
- `.mkv`
- stems 或多轨目录

## 导入命令

MIDI：

```bash
cd /mnt/sdb/gm/zyh/music_role_arranger
conda run -n lead_inst python scripts/ingest_media.py \
  --input data/hard_set/raw/inbox/your_file.mid \
  --song-id hard_001_piano_register_crossing \
  --output-root data/hard_set \
  --source "user-provided MIDI" \
  --license "research use / user-owned"
```

音频或视频：

```bash
cd /mnt/sdb/gm/zyh/music_role_arranger
conda run -n lead_inst python scripts/ingest_media.py \
  --input data/hard_set/raw/inbox/your_file.mp4 \
  --song-id hard_003_instrument_handoff \
  --output-root data/hard_set \
  --source "user-provided media" \
  --license "research use / user-owned"
```

不要使用来源不明或许可不清的音乐。

## Animenz 候选片段优先标注建议

优先从以下 3 个片段开始：

1. `【Animenz】Melissa – 钢之炼金术师 OP1 钢琴版_accomp.mid`
   - 时间：270.0-290.0s
   - 原因：高音区伴奏、琶音/分解和弦、中声部旋律可能性、内声部复杂。

2. `【Animenz】为美好的世界献上祝福！OST组曲 钢琴版_accomp.mid`
   - 时间：340.0-360.0s
   - 原因：高音区伴奏、八度加厚、琶音/分解和弦、中声部旋律可能性。

3. `【Animenz】一番の宝物 - Angel Beats! OST 钢琴版_melody.mid`
   - 时间：320.0-340.0s
   - 原因：复音密度高，疑似旋律在中声部，适合检查 melody MIDI 中是否仍需
     细分声部。

可先打开：

```text
data/hard_set/manifests/animenz_first_batch_candidates.json
```

再用 Streamlit 工具按候选时间段建立人工标注。
