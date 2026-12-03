# Benoit basic skill: BICYCLE RUSH

The basic-skill button now makes Benoit ride the bicycle himself, wearing an orange
cycling helmet and cyan sports sunglasses. He rides across the opponent's activation
position three times, skids at the turns, and rides back to his starting position.
The return leg deals no damage. The former independent rolling bicycle is no longer
spawned by this skill. The shield and Triple Orbital Strike ultimate are unchanged.

- Cooldown: 5 seconds from activation.
- Damage: 6 + 6 + 8 = 20; only the third hit causes knockdown.
- Guard chip across all three passes: 2 + 0 + 2 = 4.
- Each pass has its own collision check and unique hit ID. The route is fixed at
  activation, so the opponent can move/jump out or block each incoming pass.
- The rider is protected from attacks throughout the ride, including turns and the
  return. Protection ends when the ability finishes; round/KO cleanup still applies.
- Ordinary completion returns to the activation position. Normal body separation
  resumes afterward if another fighter occupies that position.
- The route stays within the arena and has a four-second safety cap. Input is not
  buffered into another action while riding. Round/KO cleanup removes the ride.

`assets/benoit/rider_sheet.png` is original generated artwork, four transparent
pedaling frames in a 2x2 grid. Frames are extracted and pre-scaled at renderer
initialization, with cached mirrored and leaning variants. The older character,
shield, portrait and satellite assets are retained.

`assets/audio/combat/benoit_skid_0.wav`, `_1.wav`, `_2.wav` are original synthesized
tire-friction squeals. The existing audio manager randomly varies the skid cue
without immediately repeating the same recording. `benoit_pedal_start.wav` adds a
short gear/pedal sound. Rebuild using `python -m game1.tools.generate_cycling_audio`.

Checks include both player slots, left/right casts, both arena corners, damage and
guard budgets, exact return, moving-target misses, riding protection, reset, prevention
of extra attacks during the ride, sprite loading and sound loading/playback requests.
The existing orbital-strike, shield, combo and special-presentation checks are also
run. Visual captures are in `tests/artifacts/cycling/preview.png`.

No FPGA protocol, Verilog, controller mapping, ultimate values or background changes.
Physical speaker balance and FPGA hardware need interactive testing; automated
checks use SDL dummy audio/video.
