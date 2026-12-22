# Fitting a sound

How to change a sound to fit a moment, and how its level works. In a cue, `rate` and `length` do the rate change and the trim with its fade; the rest is for choosing those numbers. Adapted from SFX Kit's guide; it holds for the recorded sounds too, whose `adapt` is set more cautiously.

## Rate, length and loops

- **Rate:** `adapt.rate` is how far a sound can be slowed or sped up; its pitch moves with it, and so do its times
  (divide them by the rate). Sounds with `[1, 1]` keep their rate: the tuned ones, and a few whose pitch must stay
  true.
- **Fitting a length:** a sound that runs with an action, builds up to an arrival or follows a release has a
  `span_seconds`: the length of moment it fits at rate 1. The rate that fits a moment exactly is `span_seconds` ÷ the
  moment's length, within `adapt.rate` (`fits_seconds` is that range). A whoosh has no span: its `fits_seconds` are
  the lengths of move it suits.
- **Shortening:** a sound that runs with an action (`action-start`) can lose its end, where the action ends; a build
  that ends on its sync point (`arrival`) can lose its start instead. To drop a later part of a sound, cut just before
  that part's time in `parts`.
- **Trims and fades:** trims are in the file's own seconds (after a rate change, trimming t seconds takes t ÷ rate off
  the timeline). The files start and end on silence, so a cut part-way through a sound needs a short fade to avoid a
  click: 10 to 30 ms on a trimmed start, 20 to 50 ms on a cut end (300 ms or more for a long tail). `adapt.notes` says
  more for each sound.
- **Loops:** clocks, typing, applause, static and chatter loop well from their middle, with a short crossfade.
- **Tuning:** the tuned sounds are in C major, so they agree with each other, and each has a `tuning`. Most use only
  its pentatonic notes (C, D, E, G and A: `C major pentatonic`), which also sit with music in G or F major, or in A, E
  or D minor; three use a B or an F as well (`C major`), and the 808-style basses sit on C.

## Levels

Gains here are relative to each file as it is (0 dB).

- **Matched levels.** Every file sits on one loudness scale (`level.lufs`, its loudest 150 ms), so the sounds are
  level with each other as they are, and a category's intensities differ in level on purpose: soft is quieter than
  hard. `loudness` in `sounds.json` says how they're measured.
- **A reference.** At 0 dB, a medium effect's loudest moment is about −20.5 LUFS: a few dB under a voiceover mixed to
  about −16 LUFS integrated, a common level for online video.
- **Under speech.** `under_voiceover_db` (−1 to −8 dB) is how far a sound comes down, wherever its body
  (`timing.onset` to `timing.body_end`) overlaps speech, for the voice to stay clear over it. It's larger for sounds
  that compete more with a voice.
- **Sounds that cover a voice.** A sound whose `avoid_for` starts "On top of speech" masks or competes with a voice
  even when it's lowered: the bass-heavy sounds, stings, rings, the alarm, busy celebrations and noisy glitches.

## Layering

A sound's `pairs_with` lists categories it layers well with and how. The common ones:

- **Something landing:** a whoosh on the move (its sync point at the move's fastest point) and an impact on the frame it lands, the whoosh a step softer than the impact.
- **Something arriving and appearing:** a whoosh during the move and a pop as it lands, the pop lower than the whoosh.
- **A reveal:** a riser into the reveal, ending on a shimmer or a boom at its sync point.
