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
