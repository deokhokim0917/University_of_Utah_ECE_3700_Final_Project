# Special presentation update — 2026-11-26

Existing specials now have explicit cosmetic contact roles. Confirmed final hits
request up to 120 ms of shared hit-stop, bounded playfield shake, a short flash,
character-colored residue and an outlined per-hit damage number. Blocks, misses,
invulnerability and duplicate contacts do not request the new finisher feedback.
Simultaneous contacts remain separate. Effects expire and clear on round cleanup.
The HUD stays outside the new effects' clipping region.

| Character | Presentation additions |
| --- | --- |
| Bhutta | Drifting binary glyphs around the existing DEMUX sequence; purple digital fragments and stronger fourth-hit feedback. |
| Benoit | Descending lock reticles at the actual locked positions, short warning cues, wider third-beam glow and cooling vapor. |
| Bellows | Speaker charge vibration, expanding sound rings and bass impact, retaining the existing hammer/wrench cue timing. |
| Fatemeh | Traces on the actual danger zones, converging pre-discharge electricity and branching lightning on the final hit. |
| Habtamu | Rising energy, progressive shake, tear flash, original synthesized energy growl and a brief outline of the real muscular sprite. Transformation does not inflict damage. |
| Deokho | Background spotlight during the question, 15% larger existing verdict stamp, red impact residue. Question and choice timings are unchanged. |
| Junho | Water gathering at the planned bottle position, release spray and ripples, stronger final contact. Existing bottle-filling animation remains. |

The shared portrait cut-in gains an expanding colored motif and one activation
cue per queued cut-in. Final contacts briefly duck BGM using the existing audio
manager. Five original WAV files live in `assets/audio/combat/cinematic_*.wav`;
`python -m game1.tools.generate_cinematic_audio` rebuilds them using only the
standard library. Existing announcer lines and music are retained.

Combat damage, ranges, cooldowns, hitboxes, ability timelines, animation assets,
input mappings and hardware/protocol files are not changed. Hit-stop adds a short
presentation pause, through the existing session mechanism, without advancing
combat timers. No new stage/background selection system is included in this update.

## Verification

Environment: Python 3.12.10, Pygame 2.6.1, SDL dummy video/audio drivers.

- New presentation tests cover all seven real casts, both player slots, ordinary
  mobile opponents and the training dummy; guard/immunity/miss/duplicate gates;
  independent simultaneous events; bounded lifetime; HUD clipping; queued cue
  deduplication; and loading/playback requests for all five WAVs.
- Comparison with the added contact feedback disabled produces identical combat
  traces per simulation step for all seven characters.
- Special damage observed: Bhutta 32, Benoit 36, Bellows 32, Fatemeh 32,
  Deokho 28, Junho 32; Habtamu transformation 0.
- The presentation, current Bhutta shadow-sequence and Deokho balance tests pass
  (17 test methods, including multiple per-character/per-side subtests).
- `python -m game1.tools.preview_specials` renders full live training casts for
  all seven characters. Captures are in `tests/artifacts/specials/`.
- `python -m game1.main --smoke 360 --demo --demo-character professor_bhutta`
  exits successfully using the real application loop with audio enabled.
- Entire legacy suite before changes: 547 tests, 50 failures, 3 errors.
  Full run after integration: 553 tests, 50 failures, 3 errors. Three additional
  targeted methods were subsequently added and passed separately. The full
  suite is NOT green; failure details are in `tests/artifacts/specials/regression.log`
  and `regression.json`. Existing checks include superseded controls, clone chase
  behavior, resource hashes and obsolete state assumptions; they were not rewritten.
- Stress sample: drawing seven simultaneous new finishing overlays averaged
  1.88 ms/frame locally; this is the new overlay only, not a full-game FPS claim.

Actual speaker balance, controller feel and physical FPGA operation require an
interactive playtest; dummy-driver playback verifies loading and code paths only.
