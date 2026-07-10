# R1 Failure Analysis

Status: preliminary. True model errors cannot be analyzed until the author
checkpoint and MedleyDB audio stems are available and real inference is run.

## 1. What R1 Can Solve

R1 directly addresses frame-level lead instrument detection in multitrack music.
It is useful as a Phase 0 baseline because it:

- Operates on multitrack/stem audio rather than only a mixed waveform.
- Produces time-varying lead labels.
- Includes MedleyDB lead annotations that can seed our dynamic role schema.
- Uses MERT audio features and channel attention, which are relevant to our
  future role model audio branch.

## 2. What R1 Cannot Solve By Itself

R1 predicts a lead instrument/channel, not a full musical role graph.
It does not directly model:

- Multiple simultaneous primary melodies.
- Counter-melody vs primary melody distinction.
- Accompaniment, bass, ornament, and fill roles.
- Theme identity and theme handoff.
- Local streams inside one instrument track.
- Symbolic note-level melody lines.

## 3. Lead Instrument vs True Primary Melody

R1's target is closer to "currently predominant/lead instrument" than to
"primary melody stream." A lead instrument can play a solo, fill, or salient
gesture that is not the core theme. Conversely, a true theme may be embedded
inside a polyphonic instrument track.

## 4. Same-Instrument Multi-Voice Limit

R1 labels whole channels. It cannot distinguish piano right hand from left hand,
or melody from accompaniment inside the same piano stem.

## 5. Piano Left/Right Hand

R1 has no explicit left/right-hand representation. For piano-heavy pieces, a
separate symbolic voice-streaming module is still required.

## 6. Arpeggio, Runs, and Fill Risk

R1 does not expose technique labels. Whether it confuses salient arpeggios,
scale runs, or fills with lead must be measured after real inference. This is a
key Hard Set category for Phase 0-C.

## 7. Cross-Instrument Handoff

R1 can represent handoff as a lead-channel change over time. However, it does
not know whether the new channel continues the same theme. Theme tracking must
be added separately.

## 8. Multiple Melodies

R1 appears to assume one label per frame. It does not support shared primary
melody or ambiguous states except through an NA/no-lead class.

## 9. Reusable Parts

Reusable for this project:

- MedleyDB lead annotation format.
- 5s/2.5s segmentation strategy for bootstrapping.
- MERT audio backbone idea.
- Channel-attention comparison across stems.
- Frame-level outputs that can be decoded into smoother role paths.

Not sufficient:

- Fine-grained dynamic role recognition.
- Intra-track voice separation.
- Theme and technique reasoning.
- Ambiguity-aware annotation.

