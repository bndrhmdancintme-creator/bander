# Speed and cost plan

## Measured now

4-core cloud container, no GPU. Clip: 8 s, 1080p, 16:9 to a graded 1080x1920 reel.

| Run | Time |
|---|---|
| First run, nothing cached | 25-28 s |
| Colour changed | 9.9 s |
| Sound effect changed | 2.9 s |
| Nothing changed | 1.4 s |

The render makes no LLM calls. Expect time to grow roughly with clip length; longer footage has not been timed.

Arabic transcription, 8 read clips from the FLEURS `ar_eg` test set (108 s, 181 words). Read speech, not Gulf conversation, and a small sample, so use it to compare models rather than to predict your error rate:

| Model | Words wrong | Time |
|---|---|---|
| `base` | 33.7% | 16 s |
| `small` | 19.3% | 41 s |
| `turbo` (default) | 10.5% | 53 s |

## Rules that keep it cheap

1. **Draft first, no agents.** Run the job file; if every gate passes, stop.
2. **One failed gate, one agent.** The gate names its owner.
3. **Lock the cut before anything else.** Changing it later redoes picture and sound.
4. **Batch the choices, render once.** Four agents write four files, then one run.
5. **Smaller models for simple roles.** SFX and Optimizer run on `haiku`, the rest on `sonnet`.
6. **Agents read `run.json` and one contact sheet**, never full logs or frame dumps.
7. **`base` for drafts, `turbo` for the final captions** when footage is long.

## Next upgrades, in order

| Upgrade | Why | Expected effect |
|---|---|---|
| Save setup in the cloud environment (packages and the 1.6 GB model) | Every new container downloads them again | Removes that download from each new session |
| One ffmpeg pass for cut, crop and LUT | Up to three encodes today; in the test above the crop took 4-9 s and the grade 7-10 s | Saves most of the intermediate encode; not yet measured |
| Hand and mic detector in `track.py` | Framing uses movement as a stand-in for hands | Fewer manual looks |
| Gulf Arabic word list and corrections | Read-speech scores do not cover dialect | Cleaner SRT; measure on your own clips first |

## After every run

`python3 .claude/skills/edit-squad/scripts/squad.py memo` prints the Efficiency & Upgrade Memo, and `squad.py tokens` counts tokens per agent. "Time saved" compares with running the same stages one by one without a cache. It is not a comparison with a human editor or an LLM-driven workflow, which were not measured.
