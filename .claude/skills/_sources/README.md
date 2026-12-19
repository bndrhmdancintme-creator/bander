# Skill sources

| Skills | Source | License |
|---|---|---|
| remotion-* | github.com/remotion-dev/skills @5aa7ec5 | Remotion |
| video-editing-skill | github.com/social-media-skills/video-editing-skill @f94d051 (Arabic captions + turbo default added locally) | MIT |
| transcribe, talking-head-cut, sound-design, video-check, video-breakdown, media-picker, editable-export | github.com/EditAtlas/skills @e14eb35 | Apache-2.0 (LICENSE.txt in each) |
| motion-video-director | github.com/mattypark/Motion-graphics-skill @5db5896 (manifest credits Miftahul-Islam-Efaz) | see upstream (no LICENSE file in repo) |
| explainer-default, explainer-engaging, explainer-high-energy, motion-broll, object-separation, sound-effects | github.com/Barty-Bart/motion-graphics @3d83d98 | MIT; bundled sfx/ are CC0 (see sound-effects/LICENSES.md) |
| video-editor-setup, edit-video, rough-cut, vlog-pacing, broll, captions, voice-and-audio, music-and-sound, motion-overlays, figma-roundtrip, resolve-scripting, youtube-export | github.com/appariciojunior/video-editor-skills @6709678 | CC BY-NC 4.0 (non-commercial; see video-editor-skills.LICENSE) |

EditAtlas scripts send an anonymous run count (skill, version, ok/error, seconds) to edit.trysometh.ing.
It is turned off here with `EDITATLAS_TELEMETRY=0` in `.claude/settings.json` and `~/video-ai-stack/activate`.
appariciojunior skills assume DaVinci Resolve Studio and Epidemic Sound; their editorial rules apply without them.

Not installed: github.com/imMamdouhaboammar/motion-graphics-skills — its LICENSE is proprietary (All Rights Reserved) and forbids copying, modifying or production use without the author's written permission.
media-use-style PostHog telemetry is also disabled via DO_NOT_TRACK=1 / HYPERFRAMES_NO_TELEMETRY=1.
