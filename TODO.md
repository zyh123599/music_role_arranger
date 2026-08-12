# TODO — out of scope for the i18n / guided-UX task

Recorded, deliberately not implemented. Each item was found while doing the
UI/UX wrapper work and falls under the task's "范围外" list or its redlines.

## Terminology (blocks Gold quality, not this task)

- **8 of 31 enums need a project ruling, not a dictionary.** All 31 now carry a
  description, but `locales/terms.json` records where each one came from:
  12 extracted from project docs, 11 drafted from standard theory, and 8
  (`BROKEN_CHORD`, `BASS_LINE`, `COUNTERPOINT`, `ORNAMENT_FIGURE`, `FILL`,
  `INNER_VOICE`, `OTHER`, `UNKNOWN`) whose boundaries depend on this project's
  own taxonomy choices. Four of them are the same design question seen four
  times: **technique describes the writing, role describes the function**
  (`BASS_LINE`/`BASS`, `COUNTERPOINT`/`COUNTER_MELODY`,
  `ORNAMENT_FIGURE`/`ORNAMENT`, `FILL`/`FILL_TRANSITION`). The drafts assume
  that principle; confirming it is a domain decision. See `GLOSSARY_REVIEW.md`.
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
