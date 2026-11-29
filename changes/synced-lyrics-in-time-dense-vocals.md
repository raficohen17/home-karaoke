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

→ in specs/lyrics-engine.md (Lyrics waterfall; D-lyrics-engine-11). Pasted LRC takes the same path ("like LRCLIB lyrics").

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

- [x] Tests first (`tests/test_lrc.py`): `aligner_offset` — 5 tests (agreed +3s shift with 2 outlier
      lines, disagreement → None, no words, beyond ±30s, empty lines ignored); failed on import first.
- [x] Tests first (`tests/test_cache_vocals_engine.py`): aligner shift used and one alignment run,
      activity fallback on disagreement and on alignment failure, pasted LRC via the aligner — 4 new
      tests, 2 adjusted for the `(lines, offset, source)` return.
- [x] `karaoke/lrc.py` `line_start_deltas`, `aligner_offset`; `karaoke/engine.py` `time_synced`
      (one `_align_lines` run → `correct_synced` → `_with_word_times`); `karaoke/pipeline.py`
      writes `offset_source` on build, paste and relyric. Commit 11f09ba on the branch.
- [x] Requirements moved to `specs/lyrics-engine.md` with D-lyrics-engine-11, same commit 11f09ba.
- [x] Regression on the cache (2026-11-29, aligner run on each synced song's stored lyrics): 10 of 12
      move ≤ 0.1s (agreement 0.76–1.00); "stupid song" `Rt9tW3cMLhI` −0.45s (first line 10.27s →
      9.82s, vocals from 9.7s: closer); "Shake It Off" `Z4A9ZZo_rAE` −0.46s (agreement 0.68,
      slightly early is the safe side, D-lyrics-engine-3); `zO6D_BAuYCI` +2.91s (agreement 0.56).
- [x] Hot-fix undone (`.bak` restored), `--relyric-all` run 2026-11-29, exit 0, no errors. Synced
      songs (offset, source, coverage): יש בי אהבה +0.4 aligner 0.95; Getaway Car −0.2 aligner 0.95;
      stupid song +1.7 aligner 0.90; Let It Go +0.3 aligner 0.95; Shake It Off +0.0 aligner 0.75
      (was 0.64); Electric Avenue −0.6 aligner 0.87; Bohemian Rhapsody +1.4 aligner 0.90; Love Is an
      Open Door −2.1 aligner 0.96; Dancing Queen +1.6 aligner 0.84; Crazy Little Thing Called Love
      +3.5 aligner 0.70 (was +0.6, 0.23; first line 9.19s, first sung word ~9.0s). Pasted songs
      (vampire, מיליון דולר) keep their offsets by design (relyric only refreshes their word times).
- [x] `uv run pytest`: 162 passed (2026-11-29). Push and PR: see Verification.

## Surface review

Surface review: N/A — AGENTS.md declares no surface review; the change alters a cached file's
timing and one new `meta.json` field, read by nothing but humans.

## Verification

- Pushed as raficohen17/home-karaoke#7 (branch `feature/synced-lyrics-in-time-dense-vocals`,
  2026-11-29). CI: none — the repository has no checks; local `uv run pytest` 162 passed and
  `node --test tests/js/` 15 passed on 45d2a23.
- Release: none yet — per AGENTS.md "released" is `main` at a tagged commit started on the TV
  machine; pending merge of #7. Task SHAs to be re-recorded once on `main`.
- Next: `/kyspec-verify` in a fresh thread after the merge, on the TV.
