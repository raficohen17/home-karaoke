# Synced lyrics in time on songs with dense vocals

Source: karaoke night 2026-11-25, Queen "Crazy Little Thing Called Love" (`zO6D_BAuYCI`) showed every
line about 3s early.

## Why

LRCLIB timings are for the album recording, and the engine shifts them to fit this video's vocals
(D-lyrics-engine-1). When the singer barely pauses, the vocal-activity overlap score is nearly flat
and a false peak wins. On `zO6D_BAuYCI` (vocals active 63% of the time) the score peaked at +0.6s
(730) while the right shift, about +3.5s, scored 709. Every line was ~3s early, and because the
words then fell outside their line windows, word coverage dropped to 23% and the song lost its
word-by-word highlight too. Outcome a singer can see: on that song, and on any song like it, each
line lights up when the singer starts it, with word timing, after `--relyric-all`.

## Specs

`specs/lyrics-engine.md`, "Lyrics waterfall" — the first scenario becomes:

- WHEN LRCLIB (searched under every title/artist alias) returns synced lyrics with a matching title
  and artist whose duration is within ±2s of the audio THEN the line text is aligned to
  `vocals.flac`, the lines are shifted by the median gap between each line's start and its first
  aligned word (D-lyrics-engine-11), written to `lyrics.lrc`, and `lyrics_mode` is `synced`.
- WHEN fewer than half the lines start within 0.8s of that median shift, or alignment fails, THEN
  the shift is the one that best lines the lyric lines up with vocal activity (D-lyrics-engine-1).
- `meta.json` records `lyrics_offset` and `offset_source` (`aligner` or `activity`).
- WHEN "Crazy Little Thing Called Love" (`zO6D_BAuYCI`) is re-lyricked THEN its first line starts
  within 0.5s of the first sung word (~9.0s) and it keeps word times (coverage ≥ 35%).

"Pasted lyrics": a timestamped paste is offset-corrected the same way (no wording change: "like
LRCLIB lyrics").

## Prior art

- D-lyrics-engine-1 (activity-overlap offset) — override: it stays only as the fallback; restated as D1, D2.
- D-lyrics-engine-8 (synced line starts never move) — keep: the shift is one constant for the whole
  song; relative line timing stays hand-made.
- D-lyrics-engine-10 (CTC word times centred within ±0.13s, no lead) — keep: it is why the CTC
  first-word time can be compared to an LRC line start directly.
- D-lyrics-engine-10 confidence gate (English ≥ 0.10) — keep for plain text, not used here: the
  right lyrics on `zO6D_BAuYCI` scored a mean 0.048, inside the "wrong song" range, yet 22 of 39
  lines agreed on one shift. Agreement, not confidence, is the gate for the shift (D2).
- D-lyrics-engine-3 (no lead) — keep.
- Drift, not fixed here: D-lyrics-engine-6 and -8 still say anchors need probability ≥ 0.5, while
  the code (`ANCHOR_PROB = 0.0`) and D-lyrics-engine-10 use every word — `ideas/anchor-threshold-notes-drift.md`.

## Decisions

- **D1 — The offset comes from the aligner when the lines agree on it.** For synced lyrics the
  engine already runs the CTC aligner for word times (D-lyrics-engine-8); run it once before the
  shift, map aligned words to lines by order, and take the median of (first aligned word − line
  start). The aligner places lines in the audio independently of the LRC times, so a flat activity
  score can't mislead it. Rejects tuning the activity score (hold length, penalty weight): on this
  song the true peak was 21 points below a false one, and any reweighting is tuned to one song.
- **D2 — Agreement gate: ≥ 50% of lines within ±0.8s of the median, else activity overlap.** On
  `zO6D_BAuYCI` 22/39 lines (56%) agree; with the right lyrics CTC first words are 0.07–0.28s
  median off and ≤ 19% over 1s (D-lyrics-engine-10 table), so a right alignment clears 50%
  comfortably, and a wrong or garbled one (no common shift) falls back. Rejects gating on mean CTC
  confidence (see Prior art).
- **D3 — The shift search window stays ±30s;** an aligner median outside it falls back to activity.
- **D4 — Word times are computed from the same alignment run after the shift,** so the change adds
  no second CTC pass (7–15s per song).
- **D5 — `offset_source` in `meta.json`** makes the chosen method visible when a song looks off,
  without re-running anything.

## Tasks

- [ ] Tests first (`tests/test_lrc.py`): `aligner_offset(lines, words)` returns the median shift and
      agreement share; agreed shift on a synthetic song with a +3s intro; `None` when lines disagree
      (< 50% within 0.8s); `None` with no words; outside ±30s → `None`.
- [ ] Tests first (`tests/test_cache_vocals_engine.py`): `build_lyrics` synced path uses the aligner
      shift when it agrees and the activity shift otherwise, records `offset_source`, and calls the
      aligner once; pasted LRC takes the same path.
- [ ] `karaoke/lrc.py`: `aligner_offset`; `karaoke/engine.py`: align once, choose the offset, then
      `words_in_synced` on the shifted lines; `karaoke/pipeline.py`: write `offset_source`.
- [ ] Move the Specs requirements into `specs/lyrics-engine.md`; add D-lyrics-engine-11 (D1–D5) in
      the same commit.
- [ ] Regression on the cache: for every synced song, old vs new `lyrics_offset`; any song that moves
      by > 0.3s is checked by its first-line vs `vocal_start` and coverage, listed with numbers here.
- [ ] Remove the hand hot-fix (`cache/zO6D_BAuYCI/*.bak`), then `uv run python process_song.py
      --relyric-all`; record each synced song's offset, source and coverage.
- [ ] `uv run pytest` green; push the branch, open the PR.

## Surface review

Surface review: N/A — AGENTS.md declares no surface review; the change alters a cached file's
timing and one new `meta.json` field, read by nothing but humans.

## Verification

Pending.
