# Countdown before the lyrics come back

Source: request on 2026-11-29, after karaoke night 2026-11-25 ("when there's a long lull in the
singing, show some signal the lyrics are about to start again").

## Why

During an instrumental break or a long intro the TV keeps the last sung line highlighted, or shows
nothing, so the singer can't tell when to come back in and misses the first words. In the cache,
11 of 18 songs have a gap of 10s or more between line starts, up to 33.5s mid-song
(`jud8951H48o`), and intros run up to 28s (`ScSHEnFNRck`). Outcome a singer can see: in every
break of 8s or more, the finished line fades, the next line waits in view, and a countdown shows
the last seconds before it starts, on every song in the library with no re-processing.

## Specs

`specs/karaoke-player.md`, new requirement after "Word-by-word highlight":

### Lull countdown

A lull is a stretch of 8s or more from the end of one sung line (or the song's start) to the next
line's start. A line ends at its last word time + 0.6s when it has word times, at an empty LRC line
(`♪`) that follows it, or else 5s after its start, and never after the next line starts.

- WHEN the song position enters a lull THEN the finished line stops being highlighted and the next
  line shows below a "♪" marker as the upcoming line, not highlighted.
- WHEN 4s or less remain before the next line THEN four dots appear above it and one goes out each
  second, the last at the line's start.
- WHEN the next line starts THEN the dots and marker disappear and the line highlights as usual.
- WHEN the singer seeks into a lull, or `/tv` reloads mid-lull THEN the countdown shows the time
  actually left.
- WHEN the gap is shorter than 8s THEN nothing changes from today.
- Applies to `synced` and `aligned` lyrics; `teleprompter` and `none` are unchanged.

## Prior art

- karaoke-player "BiDi-safe lyrics" (active line centred, two lines of context) — keep: the upcoming
  line takes the active slot during a lull; `dir="auto"` holds for it.
- karaoke-player "Word-by-word highlight" — keep; word times also give the line end used here.
- karaoke-player "Song clock" — keep: the countdown reads the same song position, so seek, pause and
  reload need nothing extra.
- karaoke-player "Teleprompter" (scrolls from `vocal_start`) — keep, out of scope.
- lyrics-engine D-lyrics-engine-8 (synced words run on at the singing rate, squeezed before the
  next line) — keep: a synced line's last word time is a reasonable line end.
- AGENTS.md rule "a pure function per decision in the player's JS" — keep: the lull decision goes in
  `core.js`.
- `ideas/` holds nothing on this.

## Decisions

- **D1 — Computed on the TV from the lyrics, not from vocal activity in the engine.** Line starts,
  word times and empty lines are already in `lyrics.lrc`, so every cached song gets the cue on its
  next load. Rejects storing lull times in `meta.json` from `vocals.flac` activity: it needs a
  `--relyric-all` and ties the cue to the stem threshold, while the lyrics are what the singer reads.
- **D2 — Lull threshold 8s.** Under 8s the singer is still in the song's phrasing; the measured
  gaps of 10s and more are instrumental breaks and intros. Rejects 5s: the countdown would fire
  between ordinary verses with long held notes.
- **D3 — Four one-second dots in the last 4s,** the familiar karaoke count-in, readable from a sofa.
  Rejects a progress bar across the whole lull: a 30s bar barely moves and says nothing about
  "now".
- **D4 — Line end fallback 5s after start** when a line has neither word times nor a following empty
  line. Long held lines may cut a lull short (no cue), which is the safe error; rejecting an
  estimate from character count, which varies too much between Hebrew and English.
- **D5 — One pure function `lullState(lines, t)`** in `core.js` returns `{ next, left }` or `null`;
  `tv.js` only renders it.

## Tasks

- [ ] Tests first (`tests/js/core.test.mjs`): `lineEnd` (word times, following empty line, 5s
      fallback, capped at next start); `lullState` for intro, mid-song break, gap under 8s (null),
      exactly at the next line start (null), seek into the middle of a lull (`left` correct), last
      line (null after it).
- [ ] `karaoke/static/core.js`: `lineEnd`, `lullState`.
- [ ] `karaoke/static/tv.js`, `tv.html`, `tv.css`: render the upcoming line, "♪" marker and four
      dots from `lullState` in the lyrics loop; no change to the song clock.
- [ ] Move the requirement into `specs/karaoke-player.md` with design notes D-karaoke-player-3 (D1–D5)
      in the same commit.
- [ ] `node --test tests/js/` and `uv run pytest` green.
- [ ] On `/tv`, play through the guitar-solo lull of `zO6D_BAuYCI` (~1:24–1:40, after the offset
      fix) and the intro of `ScSHEnFNRck`; screenshot the countdown at 3 dots; seek into a lull and
      check the dots; record here.
- [ ] Push the branch, open the PR.

## Surface review

Surface review: N/A — AGENTS.md declares no surface review; the change is rendering on `/tv` only,
with no new request, response or field.

## Verification

Pending.
