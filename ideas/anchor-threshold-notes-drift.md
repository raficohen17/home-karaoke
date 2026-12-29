status: seed

# Anchor threshold: design notes disagree with the code

D-lyrics-engine-6 and D-lyrics-engine-8 in `specs/lyrics-engine.md` say a word is an anchor only at
probability ≥ 0.5. The code uses `ANCHOR_PROB = 0.0` (`karaoke/engine.py`), as D-lyrics-engine-10
decided. The older notes should be restated as superseded so the spec reads one way.
