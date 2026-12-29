# Karaoke player

The full-screen `/tv` page. Code: `karaoke/static/tv.html`, `tv.js`, `tv.css`, `core.js` (pure logic,
tested with `node --test tests/js/`).

## Requirements

### Audio unlock

`/tv` starts behind a full-screen "Tap to start" that resumes the `AudioContext`; later songs start
without a gesture.

- WHEN `/tv` loads THEN it shows "Tap to start" until tapped, plays nothing before the tap (even
  where the browser allows autoplay), and `/remote` shows "TV needs a tap".

### One playing screen

- WHEN a second `/tv` is tapped THEN every other `/tv` stops its audio and shows "Play on this
  screen", so the song never plays from two places; the tapped screen continues from the song's
  current position.
- Only the playing screen reports position and pause state to the server.

### Dual-stem playback

Both stems play from one `AudioContext`, each through its own `GainNode`, started with the same
`start(when, offset)` so they stay sample-aligned.

- WHEN the vocal guide moves between 0% and 100% (TV or remote) THEN the vocal gain glides to
  (level)² over ~50ms with no click; the instrumental stays at full gain.
- WHEN the singer seeks, pauses or resumes THEN both stems are recreated at the same `when` and offset.

### Song clock

Song position is `ctx.currentTime − startedAt + offset − ctx.outputLatency`; lyrics and video follow it.

- WHEN video drift from the song clock is between 0.05s and 0.5s THEN `video.playbackRate` is 0.95 or
  1.05 until it is back under 0.05s.
- WHEN drift exceeds 0.5s THEN the video seeks once, and not again for 1s.

### BiDi-safe lyrics

Each lyric line has `dir="auto"` and `unicode-bidi: plaintext`; the active line is highlighted,
enlarged and centred, with two lines of context, over the video dimmed to `brightness(0.35)`.

### Word-by-word highlight

- WHEN the active line has word times THEN its words start white and turn gold one by one as each
  word's time is reached; lines without word times highlight as a whole.

### Lull countdown

A lull is a stretch of 8s or more from the end of one sung line (or the song's start) to the next
line's start. A line ends at its last word time + 0.6s when it has word times, at an empty LRC line
(`♪`) that follows it, or else 5s after its start, and never after the next line starts
(D-karaoke-player-3).

- WHEN the song position enters a lull THEN the finished line stops being highlighted and the next
  line shows below a "♪" marker as the upcoming line, not highlighted.
- WHEN 4s or less remain before the next line THEN four dots replace the marker and one goes out
  each second, the last at the line's start.
- WHEN the next line starts THEN the dots disappear and the line highlights as usual.
- WHEN the singer seeks into a lull, or `/tv` reloads mid-lull THEN the countdown shows the time
  actually left.
- WHEN two consecutive words of the active line are 8s or more apart (last word + 0.6s to the next
  word; LRCLIB stamped the line before an instrumental break) THEN the line waits and counts in the
  same way, and highlights again at its next word.
- WHEN the gap is shorter than 8s THEN lines highlight as they always have.
- Applies to `synced` and `aligned` lyrics; `teleprompter` and `none` are unchanged.

### Matched stems

- WHEN a song loads THEN both stems are fetched with the song's `stems_version` in the URL and must decode
  to the same length (else both are refetched uncached), and `/media` is served with
  `Cache-Control: no-cache`, so an old stem is never paired with a new one after `--restem-all`.

### Teleprompter

In `teleprompter` mode the text scrolls from `vocal_start` to `vocal_end`, with speed nudges on `/tv`
and `/remote`.

### Resume after reload

- WHEN `/tv` reloads mid-song THEN it resumes the current song from the last position it reported
  (every second).

## Design notes

- **D-karaoke-player-1 — Rate nudge before seeking.** Seeking H.264 lands on keyframes, so seeking at
  every small drift stutters. Rejects a hard seek at 0.15s.
- **D-karaoke-player-2 — Decoded AudioBuffers, not media elements.** `AudioBufferSourceNode.start(when)`
  is the only browser API that starts two tracks on the same sample. Costs ~170MB RAM per 4-minute song.
- **D-karaoke-player-3 — Lull countdown computed on the TV from the lyrics.** In an instrumental break
  the last line stayed highlighted and singers missed their way back in; in the cache 11 of 18 songs
  have 10s+ between line starts, up to 33.5s mid-song. Line starts, word times and empty lines are
  already in `lyrics.lrc`, so the cue needs no re-processing and follows the song clock through seek,
  pause and reload. A lull is 8s or more (shorter gaps are phrasing); four one-second dots in the last
  4s are the familiar count-in. A line with neither word times nor a following ♪ line ends 5s after
  it starts, so a long held note can only cut a lull short, never fake one. Pure logic in `core.js`
  (`lineEnd`, `lullState`, `cueDots`). Rejects lull times from `vocals.flac` activity in `meta.json`
  (needs a re-run and ties the cue to the stem threshold, while the singer reads the lyrics), a
  progress bar across the lull (a 30s bar barely moves), and a 5s threshold (fires between verses
  with long held notes). A gap between words inside a line counts too: on "Crazy Little Thing Called
  Love" LRCLIB stamps "I gotta be cool relax, get hip" at 1:23, inside the guitar solo, and the
  aligner puts its second word at 1:37.8, so without it the line stayed lit through the solo
  (checked on `/tv` 2026-11-29: count-in from 1:34, highlight at 1:37.8). Rejects moving that line's
  start in the engine, which would override D-lyrics-engine-8 for one bad stamp.
