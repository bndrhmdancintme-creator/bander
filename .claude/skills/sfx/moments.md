# Moments

Common on-screen moments and sounds made for them. Every sound named here has siblings in [catalogue.md](catalogue.md) (other intensities, weights, lengths and takes), and each sound's `use_for`, `avoid_for` and `tags` in `sounds.json` say what it suits. A name ending in `-*` is a set of takes: put the pattern in the cue and they rotate. A pattern takes turns through everything it matches, so name the weight or intensity (`hit-wood-medium-*`, not `hit-wood-*`).

| On screen | Synthesized | Also | Recorded or game UI |
| --- | --- | --- | --- |
| Text, an icon or a card appears | `pop-small-in`, `pop-medium-in` | `appear-materialise` for a soft, magical entrance | `ui-drop-*`, `ui-pluck-*` |
| Something disappears | `pop-small-out`, `appear-poof` | `appear-dissolve` for a soft exit |  |
| Items appear one by one (a list, bullet points) | `tone-step-1` to `tone-step-5`, rising in order | a soft pop for each |  |
| Something slides or moves across | `whoosh-fast-soft` (a move of 0.12 to 0.44 s), `whoosh-medium-soft` (0.28 to 0.81 s), `whoosh-slow-soft` (0.52 to 1.5 s) | medium and hard intensities for bigger, bolder moves | `whoosh-air-*` (about a second) |
| A quick flick, or a line or arrow drawing in | `swish-medium`, `zip-in-medium` | `zip-out-medium` for something leaving |  |
| A finger swiping in an app demo | `swipe-fast-soft`, `swipe-medium-firm` |  |  |
| Something lands or settles | `impact-light-firm`, `impact-medium-soft` | heavier weights for bigger things | `thud-medium-*`, `thud-heavy-*`; `hit-wood-medium-*`, `hit-metal-medium-*`, `hit-glass-medium-*` for a known material (`-light-*` or `-heavy-*` for smaller or bigger things) |
| A big title or logo slams in | `cinematic-drum-big`, `impact-deep-hard` | `boom-hit-medium` and the other booms | `hit-punch-heavy-*` |
| A reveal after a build | `riser-2s-soft`, ending on `shimmer-medium-bright` or `boom-hit-medium` | the riser's sync point is its end |  |
| Something collapses or is pulled away | `reverse-whoosh-short-soft` |  |  |
| A scene change | `whoosh-slow-medium`, or `reverse-whoosh-medium-soft` into the cut |  | `whoosh-air-*` |
| Zooming in or out | `move-zoom-in` (a zoom of 0.38 to 0.54 s), `move-zoom-out` |  |  |
| A slow zoom or a camera push (a second or more) | `whoosh-slow-soft` for a push of up to 1.5 s | `riser-1s-soft` or `riser-2s-soft` when it builds to a reveal |  |
| Bouncing, springing or spinning | `move-bounce`, `move-spring`, `move-spin` |  |  |
| A shape grows, shrinks or changes | `transform-grow`, `transform-shrink`, `transform-morph` | `transform-fill` for filling up | `ui-maximize-*`, `ui-minimize-*` |
| A card flips over to reveal | `appear-flip-quick`, `appear-flip-slow` |  |  |
| A button pressed or a screen tapped | `click-button-medium`, `click-tap-medium` | `click-mouse-medium` for a cursor | `ui-click-*` |
| A cursor hovering, a highlight moving | `click-hover-soft` |  |  |
| A setting switching on or off | `click-toggle-on-medium`, `click-toggle-off-medium` |  | `ui-switch-*`, `ui-toggle-*` |
| Typing on a keyboard | `keyboard-typing-steady-medium` | `keyboard-letter-medium` per key, `keyboard-return-firm` for Enter |  |
| Typing on a phone | `click-tap-soft` on each character | `phone-keypad` for dialling a number |  |
| Handwriting, drawing, a tick | `writing-pen-write`, `writing-marker-draw`, `writing-pen-tick` | `writing-highlighter` to highlight | `ui-scratch-*` for crossing out |
| Done, correct, success | `notification-success-soft`, `notification-success-chime` | eight more successes | `ui-confirmation-*` |
| Wrong, an error | `notification-error-soft`, `notification-failure-knock` | eight more failures | `ui-error-*` |
| A message arrives or is sent | `notification-message-in-soft`, `notification-message-out-soft` |  |  |
| A phone buzzes or rings | `phone-vibrate-table`, `phone-ring-modern` |  |  |
| A number counts up or down | `data-countup-medium`, `data-decrease-medium`, then `data-number-land` | three lengths of each |  |
| A chart or a bar appears | `data-chart-reveal`, `data-bar-grow` | `transform-grow` for a bar that grows for longer |  |
| Progress or loading | `data-progress-short`, `digital-process-subtle` |  |  |
| Money, prices, payments | `money-register`, `money-coin-drop`, `money-card-tap` |  |  |
| Time, deadlines | `time-clock`, `time-clock-fast`, `time-countdown` |  |  |
| A highlight, something special | `shimmer-short-soft`, `tone-ding-mid` |  | `ui-glass-*`, `ui-confirmation-*` |
| Celebrating a win | `celebration-popper`, `celebration-applause-small` | `celebration-fireworks` for the biggest |  |
| Technology at work: data, AI | `digital-scan-clear`, `digital-process-clear`, `digital-hacker` |  |  |
| Errors, hacks, security | `digital-glitch-clear`, `digital-static`, `digital-denied`, `digital-breach` | `digital-decrypt` for access granted | `ui-glitch-*` in quick bursts |
| A device switching on or off | `digital-power-up`, `digital-power-down` |  |  |
| Paper, books, boxes, tools | `props-page-turn`, `props-box-open`, `props-scissors` | `foley-paper-touch` and the other materials |  |
| Locks, latches and machines | `mechanical-lock-light`, `mechanical-switch-heavy` |  |  |
| An opening: the logo or title at the start | a long sting, such as `sting-bright-long` or `sting-airy-long`: its lead-in builds to the logo | `riser-1s-soft` into `shimmer-medium-bright` for a title |  |
| The logo at the end | `sting-warm-short` | seven characters (warm, bright, bold, minimal, playful, tech, airy) in two lengths; `shimmer-short-bright` for a logo less than a second before the end |  |
| A character walks or runs |  |  | `footstep-<surface>-*`: carpet, concrete, grass, snow or wood, one per step |
| A fight, a punch, a hard accent on a beat |  |  | `hit-punch-medium-*`, `hit-punch-heavy-*` |
| Metal, glass, wood, plates, tins, a bell, rock |  |  | `hit-<material>-<weight>-*` in material hits |
| People talking, a busy room |  |  | `crowd-chatter-*` with a `length` for the moment |
| A question appears |  |  | `ui-question-*` |
| A list scrolls, a wheel spins |  |  | `ui-scroll-*` (a second long) |
| A lion or a big predator |  |  | `lion-roar-*` |

Within a category, the variants differ in the same ways:

- **Intensity:** soft and subtle variants are quieter and gentler, suited to calm, corporate or voiceover-led videos;
  harder ones are louder and sharper, suited to energetic edits.
- **Weight:** light, short sounds suit small elements; heavier, longer ones suit big things.
- **Length:** a sound that runs with an action, builds up to an arrival, follows a release or rides a move has
  `fits_seconds`: the length of moment it fits, within its rate range ([fitting.md](fitting.md) says how to fit it exactly). Hits,
  pops and clicks don't have one: their length is only their ring.
- **Takes:** recorded and game-UI sounds come in numbered takes of the same thing (`footstep-wood-1` to `-5`): rotate through them for repeats.
