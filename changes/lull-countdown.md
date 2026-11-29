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

→ in specs/karaoke-player.md (Lull countdown; D-karaoke-player-3). The marker gives way to the dots once counting starts (D3, refined while building).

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

- **D6 — A gap of 8s+ between words inside the active line is a lull too** (added while building).
  LRCLIB sometimes stamps a line before an instrumental break: on `zO6D_BAuYCI` "I gotta be cool
  relax, get hip" starts at 1:23, its second word at 1:37.8. Rejects moving the line start in the
  engine (overrides D-lyrics-engine-8 for one bad stamp).

## Tasks

- [x] Tests first (`tests/js/core.test.mjs`): `lineEnd` (word times, following ♪ line, 5s fallback,
      capped), `lullState` (intro, mid-song break, seek into it, at the next line's start, under 8s,
      after the last line, no lines), `cueDots`, and an in-line word gap (D6) — 7 tests, all failing
      first.
- [x] `karaoke/static/core.js`: `lineEnd`, `lullState`, `cueDots`, `wordGapLull`.
- [x] `karaoke/static/tv.js`, `tv.css`: upcoming line, "♪" marker and four dots from `lullState`
      in `updateLyrics`; song clock untouched; `tv.html` needed no change (the cue is built in JS).
- [x] Requirement and D-karaoke-player-3 in `specs/karaoke-player.md` (commits 0607605, 18f7417 on
      the branch, each with its code).
- [x] `node --test tests/js/`: 15 passed; `uv run pytest`: 162 passed (2026-11-29).
- [x] On `/tv` (test server on :8766, 2026-11-29): Warwick Avenue intro shows ♪ + the first line
      at 0:03, dots 4→3→2→1 from 0:24, line lights at 0:28, screenshot taken at 4 dots; normal
      singing 0:28–0:41 shows no cue; seek into the intro gives the right count. Crazy Little Thing
      Called Love solo: line waits with ♪ at 1:26, dots from 1:34, lights at 1:37.8 (D6). No console
      errors.
- [x] Push and PR: see Verification.

## Surface review

Surface review: N/A — AGENTS.md declares no surface review; the change is rendering on `/tv` only,
with no new request, response or field.

## Verification

- Pushed as raficohen17/home-karaoke#7 (branch `feature/synced-lyrics-in-time-dense-vocals`,
  2026-11-29). CI: none — the repository has no checks; local `uv run pytest` 162 passed and
  `node --test tests/js/` 15 passed on 45d2a23.
- Release: none yet — per AGENTS.md "released" is `main` at a tagged commit started on the TV
  machine; pending merge of #7. Task SHAs to be re-recorded once on `main`.
- Next: `/kyspec-verify` in a fresh thread after the merge, on the TV.
