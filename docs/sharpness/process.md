# Sharpness rethink: process log

A running record of how the ideas in [README.md](README.md) were reached:
what was read, what was measured, what each result changed. Entries are in
the order the work happened. Numbers measured in headless Chromium or Node on
a Linux container are marked as such; none of them is an iPhone measurement.

## 1. What exists today

Read `src/lib/sharpness.ts`, `src/app/extractor.ts`, `src/app/ui.ts`,
`src/lib/store.ts`, PRs #14 and #39.

- **Metric.** Crété, Dolmière, Ladret & Nicolas (SPIE 6492, 2007), the
  "blur effect": re-blur the luma with a 9-tap box filter along each axis and
  measure how much neighbour-to-neighbour variation that removes; take the
  worse axis. A 3×3 median runs first so grain isn't counted as sharpness.
  Reported as `round((1 − blur) × 100)`.
- **Where it runs.** Inside `capture()`, on a second canvas at a fixed
  1024 px longest edge, for every frame that is grabbed or batch-extracted.
  It is the largest single cost of a batch run (PR #39 halved it by inlining
  the median network; a run is about 130 ms per frame in headless Chromium).
- **Where it shows.** A number badge on each gallery tile, a
  Time / Sharpest-first switch, and "sharpness N" in the viewer's meta line.
- **What it is used for.** Only to order frames that are already captured.
  Nothing uses it to decide *which* frame to capture.

Weak points visible from the code and the PR notes, before any measurement:

1. It ranks what you already grabbed; it doesn't help you find the sharp
   frame. On a phone clip the sharp frame is usually one or two frames away
   from the one you stopped on.
2. One number for the whole picture. A sharp subject in front of a soft
   background (portrait-style video) reads as blurry; a blurred runner on a
   sharp street reads as sharp.
3. An absolute 0–100 number invites comparison across scenes, where it
   means little: a sharp shot of a white wall scores below a soft shot of
   leaves. PR #14's own test shows it flattening out (81, 80, 55, 26, 14, 16
   for 0 → 10 px of blur).
4. It doesn't say *why* a frame is soft (shake, focus, subject motion), so
   it can't say whether a neighbouring frame will be better.

## 2. Constraints every idea has to respect

From `CLAUDE.md`, `worker/index.ts` and the code:

- Nothing uploaded, nothing stored. Any per-frame scores live in memory for
  the session, like the frames themselves.
- CSP: `script-src 'self'`, no `worker-src`, so a dedicated Web Worker
  loaded from a same-origin file is allowed (a `blob:` worker is not).
  WebAssembly needs `'wasm-unsafe-eval'` added to `script-src`. A bundled
  model is fine if it is served from the app's own origin.
- Times handed to the video are frame centres from a `FrameTimeline`;
  duplicates are by frame; batch plans are capped at 300 frames and the
  store at 500.
- iOS Safari stops painting a paused, backgrounded video; anything that
  decodes after the page comes back needs `wake()` first.
- The `<video>` element the user is looking at can't also be driven by a
  background scan. A scan needs a second element or WebCodecs.

## 3. Test material

No real phone footage ships with the repo (the fixtures are tiny synthetic
clips), so two public sets were pulled, a few files at a time, with HTTP range
requests (`experiments/fetch_data.py`):

- **BSD** (Zhong et al., ECCV 2020), 2 ms / 16 ms split: real camera-shake
  video recorded through a beam splitter, so every blurred frame has a sharp
  twin taken at the same instant. 640×480. Eight test sequences of 150
  frames. This is the ground truth for "which frame is sharpest".
- **Real-Blurred-Videos** (MIT): ten real handheld clips, 100 frames each,
  1280×720, no sharp reference. Used for things that need phone-like
  resolution and real hand-held behaviour, only after the metric has been
  checked on BSD.

## 4. Is today's metric any good at the job that matters?

The job that matters is local: *among the frames around here, which is
sharpest?* So the main test (`bsd_scores.py`, `bsd_analyse.py`,
[results](experiments/results/bsd_metric_validation.md)) slides a window of
±k frames along each BSD sequence, lets each metric pick a frame, and
measures how far the pick falls short of the truly sharpest frame in the
window (SSIM to the sharp twin). The Python port of the app's metric was
first checked against the app's own reference value (0.1649540467 against
0.164954048588, float32 rounding).

What came back:

- **There is a lot to gain nearby.** In a ±7 frame window (half a second
  at 30 fps) the frame in the middle is the sharpest, within 0.01 SSIM, only
  19% of the time; on average it is 0.08 SSIM short of the best. Hand-held
  shake really does leave sharp frames between blurred ones.
- **Today's metric is the best candidate tried.** It removes 77–79% of a
  random pick's shortfall and lands within 0.01 of the best 77% of the time.
  Variance of the Laplacian, Tenengrad and a top-1% gradient measure remove
  55–64%; the median prefilter helps the Crété metric (70% without it).
  The Crété score is a ratio, so it is not thrown by a change of exposure or
  contrast between neighbouring frames; the gradient-energy measures are.
  So the reimagining keeps this metric as its core and changes what it is
  pointed at.
- **A local "sharpest 10% of tiles" variant is worse** on BSD (61–64%):
  BSD's blur is camera shake, which is global, and the per-tile scores are
  noisier. A region score has to earn its place on a different case (a moving
  subject, a soft background); see below.
- **Small analysis sizes are almost free.** Scored at 320 px it removes 78%
  (against 79% at 640); at 213 px 75%; at 160 px 71%; below that it falls
  off (59% at 107, 44% at 80). Shrinking the way a canvas does (no
  pre-filter) is no worse than an area average. What matters is the analysis
  size relative to the field of view, not the source resolution: a 1080p or
  4K phone frame shrunk to 320 px shows the same shake, in pixels, as a BSD
  frame shrunk to 320 px, if the shake is the same angle.
  (A first draft of the table claimed a BSD size S was like 3S on 1080p;
  that double-counted the resolution and was removed.)

## 5. The absolute number is not comparable between scenes

Per sequence, the median score of the sharpest tenth of frames ranges from
48 to 65, and of the blurriest tenth from 33 to 52. The blurriest tenth of
sequence 069 (52) scores above the sharpest tenth of sequence 044 (48). A
badge reading "52" is therefore a poor frame in one clip and better than the
best frame of another. Over a whole sequence the score's rank correlation
with the truth averages 0.56, and in 044 it is −0.11.

Sequence 044 shows why: it is a fast pan. Its sharpest frames are a close-up
of a fence with a flat pole and a defocused background (score 44); its
blurriest are smeared foliage (42–46). The score follows the content, not the
blur, as soon as the content changes under it. Two consequences for the
concepts:

- comparisons should be between frames that show the same scene;
- a number on a tile, read on its own, should go.

## 6. How fast can frames reach the metric?

`browser/bench.ts` with `run_bench.mjs`, headless Chromium 158 on a 4-core
Linux container, software decoding, a 300-frame 1080p30 H.264 clip made from
a real hand-held clip. Per frame:

| route | no scoring | scored at 1024 | at 512 | at 256 |
|---|---|---|---|---|
| seek to each frame (today) | 55 ms | 128 ms | 55 ms | 33 ms |
| hidden video playing at 1× | 33 ms (all frames) | | | 33 ms (all frames) |
| hidden video at 2× / 4× | 21 / 17 ms, but 20% / 50% of frames dropped | | | |
| WebCodecs `VideoDecoder` | 3.2 ms | 41 ms | 17.5 ms | 8.7 ms |

With B-frames (GOP 60) seeking gets slower (66 ms at 256) and WebCodecs
doesn't (9.2 ms). Scoring itself costs about 31–62 ms at 1024, 8 ms at 512
and 2.3 ms at 256; the rest of each WebCodecs frame is drawing it small and
reading the pixels back.

So: scoring every frame of a minute of 30 fps video (1,800 frames) takes
about 16 s through WebCodecs at 256 px, against roughly 4 minutes the way a
batch run reaches frames today. These are Chromium numbers, not iPhone
numbers, and only the ratios carry over.

WebCodecs on Safari, from Apple's release notes: video WebCodecs and 2D-only
`OffscreenCanvas` arrived in Safari 16.4; WebCodecs HEVC, which is what an
iPhone records by default, in 17.4. Feeding a `VideoDecoder` needs a
demuxer: `src/lib/mp4.ts` already reads `stts`/`ctts`/`elst`; it would also
need `stsd` (`avcC`/`hvcC`), `stsz`, `stsc`, `stco`/`co64` and `stss`.
`browser/demux.ts` is that, in about 150 lines, and decodes the test clips.
