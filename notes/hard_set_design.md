# Hard Set Design

The Phase 1 Hard Set is a 10-case evaluation and annotation plan for failures
that simple pitch, loudness, or lead-instrument heuristics are expected to make.

Template:

```text
data/hard_set/manifests/hard_set_template.json
```

The template contains placeholders only. It does not claim audio exists and it
does not include copyrighted files.

## Required Coverage

1. Piano left hand runs from low register into high register while remaining
   accompaniment.
2. Arpeggio crosses the primary melody register.
3. Scale run briefly rises above the primary melody.
4. Primary melody transfers from flute to violin.
5. Primary melody transfers from vocal to instrumental interlude.
6. Roles change inside one piano track among right hand, inner voice, and left
   hand.
7. Two instruments share the primary melody.
8. Primary melody and countermelody coexist.
9. Counterpoint has no unique primary melody.
10. Ornament, cadenza, or fill is louder or higher than the melody.

## Per-Case Metadata

Each case must record:

- source;
- license;
- local audio path;
- selection reason;
- key time ranges;
- expected difficulty;
- whether multiple reasonable answers exist;
- whether multiple annotators are needed;
- whether the example can be publicly released.

## Data Policy

Do not auto-download commercial or unclear-license music. A case may remain a
placeholder until legal audio is available.

