import json

import numpy as np
import pytest

from karaoke import engine, vocals
from karaoke.cache import REQUIRED_FILES, Cache, is_complete_dir
from karaoke.lrc import Line


def _fill(d):
    for f in REQUIRED_FILES:
        if f != "meta.json":
            (d / f).write_bytes(b"x")


def test_cache_commit_is_atomic(tmp_path):
    c = Cache(tmp_path)
    work = c.begin("abcdefghijk")
    _fill(work)
    assert not c.is_complete("abcdefghijk")
    c.commit("abcdefghijk", {"title": "t"})
    assert c.is_complete("abcdefghijk")
    assert c.read_meta("abcdefghijk")["status"] == "complete"
    assert not work.exists()
    assert c.list_complete() == ["abcdefghijk"]


def test_cache_commit_refuses_missing_files(tmp_path):
    c = Cache(tmp_path)
    c.begin("abcdefghijk")
    with pytest.raises(RuntimeError):
        c.commit("abcdefghijk", {})
    assert not c.is_complete("abcdefghijk")


def test_incomplete_meta_is_not_a_hit(tmp_path):
    d = tmp_path / "abcdefghijk"
    d.mkdir()
    _fill(d)
    (d / "meta.json").write_text(json.dumps({"status": "partial"}))
    assert not is_complete_dir(d)
    (d / "meta.json").write_text("{not json")
    assert not is_complete_dir(d)


def test_begin_discards_previous_partial(tmp_path):
    c = Cache(tmp_path)
    (c.begin("abcdefghijk") / "junk").write_text("x")
    assert not (c.begin("abcdefghijk") / "junk").exists()
    c.clear_staging()
    assert not (tmp_path / ".staging" / "abcdefghijk").exists()


def test_clear_staging_keeps_work_of_a_live_process(tmp_path):
    import os
    import subprocess
    import sys

    c = Cache(tmp_path)
    live = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        busy = tmp_path / ".staging" / "busy"
        busy.mkdir(parents=True)
        (busy / ".owner_pid").write_text(str(live.pid))
        dead = tmp_path / ".staging" / "dead"
        dead.mkdir()
        (dead / ".owner_pid").write_text("999999")
        (tmp_path / ".staging" / "nopid").mkdir()
        c.clear_staging()
        assert busy.exists() and not dead.exists() and not (tmp_path / ".staging" / "nopid").exists()
    finally:
        live.kill()
    assert os.getpid()


def test_activity_and_onsets():
    sr = 1000
    t = np.arange(10 * sr) / sr
    sig = np.zeros_like(t)
    sig[(t >= 2) & (t < 7)] = np.sin(2 * np.pi * 220 * t[(t >= 2) & (t < 7)])
    act = vocals.activity_from_samples(sig, sr, hop=0.1)
    start, end = vocals.onsets(act)
    assert abs(start - 2.0) <= 0.1 and abs(end - 7.0) <= 0.1


def test_smooth_fills_short_gaps_and_drops_blips():
    a = np.array([0, 1, 1, 1, 0, 1, 1, 1, 0, 0, 0, 0, 1, 0, 0, 0], dtype=float)
    out = vocals.smooth(a, 3)
    assert list(out[1:8]) == [1] * 7  # gap of 1 filled
    assert out[12] == 0  # single blip removed


def test_onsets_silent():
    assert vocals.onsets(np.zeros(10)) == (None, None)


def test_guess_language():
    assert engine.guess_language("נועה קירל - מיליון דולר") == "he"
    assert engine.guess_language("Olivia Rodrigo - vampire") is None


# mean CTC confidence measured 2026-11-25: right lyrics en 0.10-0.27, he 0.39-0.75; wrong song en 0.04-0.09, he 0.24
@pytest.mark.parametrize("conf,lang,err,mode", [
    (0.10, "en", False, "aligned"), (0.27, "en", False, "aligned"), (0.09, "en", False, "fallback"),
    (0.39, "he", False, "aligned"), (0.24, "he", False, "fallback"),
    (None, "en", False, "fallback"), (0.9, "en", True, "fallback"),
])
def test_decide_alignment(conf, lang, err, mode):
    assert engine.decide_alignment(conf, lang, err) == mode


def test_low_confidence_shows_text_as_teleprompter(monkeypatch, tmp_path):
    import soundfile as sf
    from karaoke import align, ctc_align, sources

    sr = 8000
    sig = np.zeros(sr * 10, dtype=np.float32); sig[sr * 2: sr * 8] = 0.3
    sf.write(str(tmp_path / "v.flac"), sig, sr)
    monkeypatch.setattr(sources, "fetch_lrclib", lambda name, d=None: [sources.LrclibHit("שיר", "זמר", 300.0, None, "שורה אחת\nשורה שתיים")])
    monkeypatch.setattr(ctc_align, "align_words", lambda v, text, lang: ([(1.0, "שורה", 0.1), (9.0, "אחת", 0.1)], 0.1))
    res = engine.build_lyrics({"title": "זמר - שיר", "channel": "x", "duration": 10}, tmp_path / "v.flac")
    assert res.mode == "teleprompter" and res.text == "שורה אחת\nשורה שתיים" and res.align_prob == 0.1


def test_no_lyrics_found_means_none_not_transcription(monkeypatch, tmp_path):
    import soundfile as sf
    from karaoke import align, ctc_align, sources

    sr = 8000
    sf.write(str(tmp_path / "v.flac"), np.zeros(sr * 4, dtype=np.float32), sr)
    monkeypatch.setattr(sources, "fetch_lrclib", lambda name, d=None: [])
    monkeypatch.setattr(sources, "fetch_shironet", lambda name: None)
    monkeypatch.setattr(align, "detect_language", lambda *a: "en")
    assert not hasattr(align, "transcribe_lines")
    res = engine.build_lyrics({"title": "singer - song", "channel": "x", "duration": 4}, tmp_path / "v.flac")
    assert res.mode == "none" and not res.lines and res.text is None


def test_good_coverage_keeps_text_with_word_times(monkeypatch, tmp_path):
    import soundfile as sf
    from karaoke import align, ctc_align, sources

    sr = 8000
    sig = np.zeros(sr * 10, dtype=np.float32); sig[sr * 2: sr * 8] = 0.3
    sf.write(str(tmp_path / "v.flac"), sig, sr)
    monkeypatch.setattr(sources, "fetch_lrclib", lambda name, d=None: [sources.LrclibHit("שיר", "זמר", 300.0, None, "שורה אחת\nשורה שתיים")])
    monkeypatch.setattr(ctc_align, "align_words", lambda v, text, lang: (
        [(2.0, "שורה", 0.9), (2.5, "אחת", 0.9), (5.0, "שורה", 0.9), (5.5, "שתיים", 0.2)], 0.7))  # all anchors
    res = engine.build_lyrics({"title": "זמר - שיר", "channel": "x", "duration": 10}, tmp_path / "v.flac")
    assert res.mode == "aligned" and [l.t for l in res.lines] == [2.0, 5.0]
    assert res.lines[1].words[1][1] == "שתיים" and 5.0 < res.lines[1].words[1][0]


def test_correct_synced_shifts_lines():
    hop = 0.1
    act = np.zeros(400)
    act[150:180] = 1  # vocals at 15-18s
    lines, off, source = engine.correct_synced([Line(10.0, "a")], act, hop)
    assert abs(off - 5.0) <= 0.2 and abs(lines[0].t - 15.0) <= 0.2 and source == "activity"


def test_classify_pasted():
    assert engine.classify_pasted("[00:01.00]a\n[00:02.00]b\n[00:03.00]c") == "lrc"
    assert engine.classify_pasted("line one\nline two\n[Chorus]\nline three") == "text"
    assert engine.classify_pasted("[00:01.00]only one timed line\nrest plain") == "text"


def test_write_lyrics_replaces_previous_format(tmp_path):
    (tmp_path / "lyrics.lrc").write_text("[00:01.00]old")
    engine.write_lyrics(engine.LyricsResult(mode="teleprompter", text="new"), tmp_path)
    assert not (tmp_path / "lyrics.lrc").exists() and (tmp_path / "lyrics.txt").read_text() == "new"


def test_vote_language():
    from karaoke.align import vote_language
    # first window fooled by an English ad-lib; the song is Hebrew
    w = [[("en", 0.61), ("he", 0.05)], [("he", 0.73), ("en", 0.21)], [("he", 0.61), ("en", 0.32)]]
    assert vote_language(w) == "he"
    assert vote_language([[("en", 0.9)], [("en", 0.8), ("he", 0.1)]]) == "en"
    assert vote_language([]) == "en"


def test_synced_lyrics_get_word_times_and_keep_line_starts(monkeypatch, tmp_path):
    import soundfile as sf
    from karaoke import align, ctc_align, sources

    sr = 8000
    sig = np.zeros(sr * 10, dtype=np.float32); sig[sr * 2: sr * 8] = 0.3
    sf.write(str(tmp_path / "v.flac"), sig, sr)
    synced = "[00:02.00]one two\n[00:05.00]three four"
    monkeypatch.setattr(sources, "fetch_lrclib", lambda name, d=None: [sources.LrclibHit("song", "singer", 10.0, synced, None)])
    monkeypatch.setattr(align, "detect_language", lambda *a: "en")
    monkeypatch.setattr(ctc_align, "align_words", lambda v, text, lang: (
        [(2.0, "one", 0.9), (2.6, "two", 0.9), (5.0, "three", 0.9), (5.7, "four", 0.9)], 0.9))
    res = engine.build_lyrics({"title": "singer - song", "channel": "x", "duration": 10}, tmp_path / "v.flac")
    assert res.mode == "synced" and [l.t for l in res.lines] == [2.0, 5.0]
    assert res.lines[0].words == ((2.0, "one"), (2.6, "two")) and res.lines[1].words[1] == (5.7, "four")
    assert res.align_coverage == 1.0 and res.offset == 0.0 and res.offset_source == "aligner"


def test_synced_lyrics_survive_alignment_failure(monkeypatch, tmp_path):
    from karaoke import ctc_align

    def boom(*a):
        raise RuntimeError("model missing")

    monkeypatch.setattr(ctc_align, "align_words", boom)
    lines = [Line(1.0, "a b"), Line(2.0, "c")]
    assert engine.add_word_times(lines, tmp_path / "v.flac", "en") == (lines, None)
    with_words = [Line(1.0, "a", ((1.0, "a"),))]
    assert engine.add_word_times(with_words, tmp_path / "v.flac", "en") == (with_words, None)


def test_needs_new_word_times_only_for_another_aligners_words():
    from karaoke import pipeline

    worded = [Line(1.0, "a", ((1.0, "a"),))]
    plain = [Line(1.0, "a")]
    assert pipeline.needs_new_word_times({"align_coverage": 0.7}, worded)  # timed by Whisper before word_aligner existed
    assert pipeline.needs_new_word_times({"word_aligner": "whisper"}, worded)
    assert not pipeline.needs_new_word_times({"word_aligner": "mms-ctc"}, worded)
    assert not pipeline.needs_new_word_times({"align_coverage": None}, worded)  # guest pasted their own word times
    assert not pipeline.needs_new_word_times({"align_coverage": 0.7}, plain)


@pytest.mark.parametrize("old,new,down", [
    ("synced", "none", True), ("synced", "aligned", True), ("aligned", "teleprompter", True),
    ("aligned", "synced", False), ("none", "aligned", False), ("aligned", "aligned", False), (None, "none", False),
])
def test_is_downgrade(old, new, down):
    from karaoke import pipeline

    assert pipeline.is_downgrade(old, new) is down


def test_redo_keeps_lyrics_when_the_source_is_unreachable(monkeypatch, tmp_path):
    import json

    from karaoke import pipeline
    from karaoke.cache import Cache

    d = tmp_path / "abcdefghijk"
    d.mkdir()
    for f in ("video.mp4", "instrumental.flac", "vocals.flac"):
        (d / f).write_bytes(b"x")
    (d / "lyrics.lrc").write_text("[00:01.00]keep me\n")
    (d / "meta.json").write_text(json.dumps({"status": "complete", "lyrics_mode": "synced", "lyrics_source": "lrclib", "language": "en"}))
    monkeypatch.setattr(engine, "build_lyrics", lambda meta, v: engine.LyricsResult(mode="none"))
    monkeypatch.setattr(engine, "add_word_times", lambda lines, v, lang: (lines, None))
    meta = pipeline.redo_lyrics("abcdefghijk", Cache(tmp_path))
    assert meta["lyrics_mode"] == "synced" and (d / "lyrics.lrc").read_text() == "[00:01.00]keep me\n"


def _synced_song(monkeypatch, tmp_path, words, calls):
    import soundfile as sf
    from karaoke import align, ctc_align, sources

    sr = 8000
    sig = np.zeros(sr * 40, dtype=np.float32); sig[sr * 8: sr * 38] = 0.3  # vocals 8-38s
    sf.write(str(tmp_path / "v.flac"), sig, sr)
    synced = "\n".join(f"[00:{5 + 5 * i:02d}.00]w{i} x{i}" for i in range(6))  # album times 5..30s
    monkeypatch.setattr(sources, "fetch_lrclib", lambda name, d=None: [sources.LrclibHit("song", "singer", 40.0, synced, None)])
    monkeypatch.setattr(align, "detect_language", lambda *a: "en")

    def fake_align(v, text, lang):
        calls.append(text)
        return words, 0.05
    monkeypatch.setattr(ctc_align, "align_words", fake_align)
    return engine.build_lyrics({"title": "singer - song", "channel": "x", "duration": 40}, tmp_path / "v.flac")


def test_synced_offset_from_aligner_when_lines_agree(monkeypatch, tmp_path):
    words = [w for i in range(6) for w in ((8.0 + 5 * i, f"w{i}", 0.05), (8.4 + 5 * i, f"x{i}", 0.05))]  # sung 3s later
    calls = []
    res = _synced_song(monkeypatch, tmp_path, words, calls)
    assert res.mode == "synced" and res.offset_source == "aligner" and abs(res.offset - 3.0) <= 0.05
    assert abs(res.lines[0].t - 8.0) <= 0.05 and res.lines[0].words
    assert len(calls) == 1  # one alignment run for offset and word times (D4)


def test_synced_offset_falls_back_to_activity_when_lines_disagree(monkeypatch, tmp_path):
    jit = (0, 7, -4, 9, -2, 12)
    words = [w for i in range(6) for w in ((5.0 + 5 * i + jit[i], f"w{i}", 0.05), (5.4 + 5 * i + jit[i], f"x{i}", 0.05))]
    res = _synced_song(monkeypatch, tmp_path, words, [])
    assert res.mode == "synced" and res.offset_source == "activity"


def test_synced_offset_falls_back_when_alignment_fails(monkeypatch, tmp_path):
    from karaoke import ctc_align

    res_calls = []
    def boom(*a):
        res_calls.append(1)
        raise RuntimeError("model missing")
    import soundfile as sf
    from karaoke import align, sources
    sr = 8000
    sig = np.zeros(sr * 20, dtype=np.float32); sig[sr * 10: sr * 18] = 0.3
    sf.write(str(tmp_path / "v.flac"), sig, sr)
    monkeypatch.setattr(sources, "fetch_lrclib", lambda name, d=None: [sources.LrclibHit("song", "singer", 20.0, "[00:05.00]a b\n[00:08.00]c d", None)])
    monkeypatch.setattr(align, "detect_language", lambda *a: "en")
    monkeypatch.setattr(ctc_align, "align_words", boom)
    res = engine.build_lyrics({"title": "singer - song", "channel": "x", "duration": 20}, tmp_path / "v.flac")
    assert res.mode == "synced" and res.offset_source == "activity" and res.offset > 3 and not res.lines[0].words


def test_pasted_lrc_offset_from_aligner(monkeypatch, tmp_path):
    import soundfile as sf
    from karaoke import ctc_align

    sr = 8000
    sig = np.zeros(sr * 20, dtype=np.float32); sig[sr * 4: sr * 18] = 0.3
    sf.write(str(tmp_path / "v.flac"), sig, sr)
    text = "[00:02.00]a b\n[00:06.00]c d\n[00:10.00]e f"
    monkeypatch.setattr(ctc_align, "align_words", lambda v, t, lang: (
        [(4.0, "a", .1), (4.5, "b", .1), (8.0, "c", .1), (8.5, "d", .1), (12.0, "e", .1), (12.5, "f", .1)], 0.1))
    res = engine.lyrics_from_paste(text, tmp_path / "v.flac", "en")
    assert res.mode == "synced" and res.offset_source == "aligner" and abs(res.offset - 2.0) <= 0.05
