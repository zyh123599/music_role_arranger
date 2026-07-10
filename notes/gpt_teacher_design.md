# GPT Teacher Design

GPT is a teacher and difficult-sample assistant, not the source of truth.
Human final labels remain separate and must not be overwritten.

## Inputs

`scripts/build_gpt_role_context.py` builds a structured JSON context from music
analysis and rule features. The context includes:

- segment position;
- bar and phrase fields when available;
- beats, bars, and chords;
- candidate voice streams;
- per-voice statistical features;
- technique candidates;
- theme similarity placeholder;
- temporary register crossing flag;
- previous and next role context fields;
- allowed role and technique enums.

## Prompt Contract

Prompt implementation:

```text
src/gpt_teacher/prompts.py
```

The prompt requires JSON-only output and explicitly disallows invented labels.

Expected output:

```json
{
  "primary_candidates": [
    {
      "voice_id": "violin_1",
      "probability": 0.78
    }
  ],
  "role_assignments": [],
  "handoff": {
    "occurred": false
  },
  "reason_codes": [
    "THEME_CONTINUITY",
    "PHRASE_INDEPENDENCE",
    "ARPEGGIO_AS_ACCOMPANIMENT"
  ],
  "needs_human_review": false
}
```

## Validation

`src/gpt_teacher/parse_response.py` parses and validates:

- malformed JSON;
- missing required fields;
- illegal role labels;
- illegal handoff types;
- illegal reason codes.

The parser is covered by unit tests using mock responses only. No paid API call
is made in Phase 1 setup.

