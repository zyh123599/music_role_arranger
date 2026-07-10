# TODO — out of scope for the i18n / guided-UX task

Recorded, deliberately not implemented. Each item was found while doing the
UI/UX wrapper work and falls under the task's "范围外" list or its redlines.

## Terminology (blocks Gold quality, not this task)

- **19 of 31 enums have no authoritative definition.** All 18 techniques plus
  `INNER_VOICE`. `locales/terms.json` marks them `[?]` and the UI says
  "awaiting definition" instead of inventing musicology. Someone with the
  domain call needs to write these. See `GLOSSARY_REVIEW.md`.
- **`notes/annotation_guideline.md` is stale.** It is the only document that
  defines roles, yet it calls itself a Phase-0 draft and its technique list
  uses enum names that no longer exist (`REPEATED_PATTERN`,
  `ORNAMENTAL_FIGURE`, `FILL_OR_TRANSITION`, `IMITATION_OR_COUNTERPOINT`).
  Reconciling it with `src/schemas/constants.py` is a data-layer decision.
- **`UNKNOWN` is shared** between `TECHNIQUES` and `THEME_VARIANTS`, and
  `AMBIGUOUS` (handoff) reads confusingly next to `AMBIGUOUS_NONE` (role).
  Renaming would change enum values — a redline.

## Annotation app

- **Theme objects are never written.** The wizard collects `theme_id` on each
  voice, but `data["themes"]` stays empty; the schema has a `theme` object with
  `variant` and `similarity_to_previous`. Deciding whether the UI should
  populate it is a data-model question.
- **Renaming a new draft after autosave leaves the old file behind.** Autosave
  writes `<song_id>.role_annotation.json`; editing Segment ID afterwards
  autosaves under the new name without removing the previous one.
- **`voice_streams` carry no time bounds.** The UI always writes
  `start: null, end: null`. The schema allows real bounds.
- **Segment editing is add/delete only.** There is no "edit committed
  segment"; the annotator deletes and re-adds.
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
