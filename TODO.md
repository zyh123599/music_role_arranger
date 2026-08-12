# TODO — out of scope for the i18n / guided-UX task

Recorded, deliberately not implemented. Each item was found while doing the
UI/UX wrapper work and falls under the task's "范围外" list or its redlines.

## Terminology

**Resolved 2026-08-12** — the 8 open boundaries were ruled on by the project;
`notes/annotation_guideline.md` was reconciled with `constants.py` in the same
pass. See `GLOSSARY_REVIEW.md` § 已裁决的条目. Still open:

- **14 enums have no definition at all.** The glossary's "31 terms" covers only
  `ROLES` (8) + `TECHNIQUES` (18) + `HANDOFF_TYPES` (5). `THEME_VARIANTS` is
  missing 4 (`ORIGINAL`, `TRANSPOSED`, `RHYTHMIC_VARIATION`,
  `ORNAMENTED_VARIATION`) and all 10 `REASON_CODES` are undefined.
  `REASON_CODES` is what the GPT teacher emits as its justification and what a
  human reads when arbitrating, so leaving it undefined costs annotator
  agreement directly. The generator now lists the gap at the end of
  `GLOSSARY_REVIEW.md`.
- **11 standard-theory definitions and all 31 bilingual labels are still
  tool-drafted** and marked as awaiting review. The rulings did not touch them.
- **`UNKNOWN` is shared** between `TECHNIQUES` and `THEME_VARIANTS`, and
  `AMBIGUOUS` (handoff) reads confusingly next to `AMBIGUOUS_NONE` (role).
  Renaming would change enum values — a redline. Note the ruling that `UNKNOWN`
  must stand alone applies to the technique list only.

## Annotation app

**Fixed 2026-08-12** after a first-run walkthrough with the annotator: the
stage/commit split, the read-only example as default selection, unbounded
window ends, the fixed-second bar presets, undeletable voice streams, and the
absence of per-track audio. See `CHANGES.md` §八.

Still open:

- **Theme objects are never written.** The wizard collects `theme_id` on each
  voice, but `data["themes"]` stays empty; the schema has a `theme` object with
  `variant` and `similarity_to_previous`. Deciding whether the UI should
  populate it is a data-model question.
- **Renaming a new draft after autosave leaves the old file behind.** Autosave
  writes `<song_id>.role_annotation.json`; editing Segment ID afterwards
  autosaves under the new name without removing the previous one.
- **`voice_streams` carry no time bounds.** The UI always writes
  `start: null, end: null`. The schema allows real bounds.
- **Segment editing is add/delete only.** There is no "edit a saved window";
  the annotator deletes and redoes it. This was the costliest gap in the
  walkthrough — fixing a single wrong end time meant re-entering every voice.
- **The tempo is not trustworthy.** `hard_002` is detected at 220 BPM, almost
  certainly double the real value. Bar-based window presets were removed
  because of it; they can return once tempo detection is verified.
- **`use_container_width` is deprecated** in Streamlit and warns on every
  dataframe render. Swapping to `width=` is a mechanical cleanup, unrelated to
  this task.

## Preview audio

- **FluidR3_GM is not obtainable.** Every public mirror checked is dead
  (keymusician S3 disabled; OSUOSL and archive.org return 404; conda-forge has
  no soundfont package). The project falls back to `TimGM6mb.sf2`, which ships
  with `pretty_midi`. Point `MRA_SOUNDFONT` at a better SoundFont if one is
  ever obtained; audio quality is noticeably worse on TimGM6mb.

## Explicitly not done (task section 9)

- Multi-annotator backend, accounts/permissions, mobile layout.
- Any "optimisation" of the annotation data layer or the schemas.
- Automatic pre-labelling or model integration.
