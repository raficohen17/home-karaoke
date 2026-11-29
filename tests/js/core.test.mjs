import { test } from "node:test";
import assert from "node:assert/strict";
import {
  parseLrc, parseWords, wordsSung, activeIndex, songPosition, driftAction, teleprompterRate, teleprompterOffset, sliderToGain, lineEnd, lullState, cueDots,
} from "../../karaoke/static/core.js";

test("parseLrc handles metadata, repeats and hebrew", () => {
  const lines = parseLrc("[ar:x]\n[00:30.00][00:10.00]פזמון, כן!\n[00:20.5]verse\n");
  assert.deepEqual(lines.map((l) => [l.t, l.text]), [[10, "פזמון, כן!"], [20.5, "verse"], [30, "פזמון, כן!"]]);
});

test("activeIndex", () => {
  const lines = [{ t: 1 }, { t: 5 }, { t: 9 }];
  assert.equal(activeIndex(lines, 0.5), -1);
  assert.equal(activeIndex(lines, 1), 0);
  assert.equal(activeIndex(lines, 8.99), 1);
  assert.equal(activeIndex(lines, 100), 2);
  assert.equal(activeIndex([], 3), -1);
});

test("songPosition subtracts output latency and clamps", () => {
  assert.equal(songPosition(110, 100, 5, 0.2), 14.8);
  assert.equal(songPosition(100, 100, 0, 0.3), 0);
});

test("driftAction nudges small drift and seeks large drift with hysteresis", () => {
  assert.deepEqual(driftAction(0.02, 10), { rate: 1 });
  assert.deepEqual(driftAction(0.2, 10), { rate: 0.95 });   // video ahead -> slow down
  assert.deepEqual(driftAction(-0.2, 10), { rate: 1.05 });  // video behind -> speed up
  assert.deepEqual(driftAction(0.8, 10, 5), { seek: true });
  assert.deepEqual(driftAction(0.8, 10, 9.5), { rate: 1 }); // seeked <1s ago: wait
});

test("teleprompter scrolls between vocal onsets", () => {
  const rate = teleprompterRate(1000, 10, 110, 200);
  assert.equal(rate, 10);
  assert.equal(teleprompterOffset(0, 1, rate, 1, 5, 10), 0);
  assert.equal(teleprompterOffset(100, 0.5, rate, 2, 20, 10), 110);
  assert.equal(teleprompterRate(500, null, null, 100), 5);
});

test("sliderToGain", () => {
  assert.equal(sliderToGain(0), 0);
  assert.equal(sliderToGain(100), 1);
  assert.equal(sliderToGain(50), 0.25);
  assert.equal(sliderToGain(150), 1);
});

test("parseLrc reads per-word times (enhanced LRC)", () => {
  const [l] = parseLrc("[00:01.00]<00:01.00>אני <00:01.40>פנתרה");
  assert.equal(l.text, "אני פנתרה");
  assert.deepEqual(l.words, [{ t: 1, w: "אני" }, { t: 1.4, w: "פנתרה" }]);
  assert.deepEqual(parseWords("plain line"), { text: "plain line", words: [] });
});

test("wordsSung", () => {
  const w = [{ t: 1 }, { t: 1.5 }, { t: 2 }];
  assert.equal(wordsSung(w, 0.5), 0);
  assert.equal(wordsSung(w, 1.5), 2);
  assert.equal(wordsSung(w, 9), 3);
  assert.equal(wordsSung([], 9), 0);
});

// ---- lull countdown (D-karaoke-player-3) ----
const L = (t, text = "la la", words = []) => ({ t, text, words });

test("lineEnd: last word + 0.6s, following empty line, 5s fallback, capped at next start", () => {
  assert.equal(lineEnd([L(10, "a b", [{ t: 10, w: "a" }, { t: 11, w: "b" }]), L(30)], 0), 11.6);
  assert.equal(lineEnd([L(10), L(12, ""), L(30)], 0), 12);
  assert.equal(lineEnd([L(10), L(30)], 0), 15);
  assert.equal(lineEnd([L(10), L(13)], 0), 13);
  assert.equal(lineEnd([L(10)], 0), 15);
});

test("lullState: intro before the first line", () => {
  const lines = [L(20), L(24)];
  assert.deepEqual(lullState(lines, 3), { next: 0, left: 17 });
  assert.equal(lullState(lines, 20), null); // the line has started
});

test("lullState: mid-song break, seek into it, and the end of it", () => {
  const lines = [L(10), L(14), L(40), L(44)]; // line 1 ends at 19, next at 40: 21s lull
  assert.equal(lullState(lines, 15), null); // line 1 still being sung
  assert.deepEqual(lullState(lines, 19), { next: 2, left: 21 });
  assert.deepEqual(lullState(lines, 37.5), { next: 2, left: 2.5 }); // seek lands here
  assert.equal(lullState(lines, 40), null);
});

test("lullState: gaps under 8s change nothing; empty lines are skipped", () => {
  assert.equal(lullState([L(10), L(17), L(24)], 16), null); // line 0 ends 15, next at 17
  assert.equal(lullState([L(0.5), L(8)], 0.2), null); // intro under 8s
  const withBreak = [L(10, "a", [{ t: 10, w: "a" }]), L(11, ""), L(30)];
  assert.deepEqual(lullState(withBreak, 20), { next: 2, left: 10 });
});

test("lullState: nothing after the last line or without lines", () => {
  assert.equal(lullState([L(10), L(14)], 100), null);
  assert.equal(lullState([], 5), null);
});

test("cueDots: four dots in the last 4s, one goes out each second", () => {
  assert.equal(cueDots(10), 0);
  assert.equal(cueDots(4), 4);
  assert.equal(cueDots(3.5), 4);
  assert.equal(cueDots(3), 3);
  assert.equal(cueDots(0.2), 1);
  assert.equal(cueDots(0), 0);
});

test("lullState: an 8s+ gap between words inside a line counts the same line back in", () => {
  // LRCLIB stamps the line before a guitar solo; its words come after it (zO6D_BAuYCI 1:23 -> 1:37.8)
  const words = [{ t: 82.92, w: "I" }, { t: 97.79, w: "gotta" }, { t: 98.5, w: "be" }];
  const lines = [L(78.93), L(82.92, "I gotta be", words), L(106.43)];
  assert.equal(lullState(lines, 83.2), null); // "I" just sung
  assert.deepEqual(lullState(lines, 90), { next: 1, left: 7.79 });
  assert.equal(lullState(lines, 97.79), null); // singing again
  const short = [L(10, "a b", [{ t: 10, w: "a" }, { t: 16, w: "b" }]), L(30)];
  assert.equal(lullState(short, 13), null); // 5.4s gap is phrasing
});
