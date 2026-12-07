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
   frame. If hand shake leaves sharp frames between blurred ones, the sharp
   frame may be a frame or two from the one you stopped on (tested in
   section 4).
2. One number for the whole picture. A sharp subject in front of a soft
   background (portrait-style video) reads as blurry; a blurred runner on a
   sharp street reads as sharp.
3. An absolute 0–100 number invites comparison across scenes, where it
   may mean little: a sharp shot of a plain wall could score below a soft
   shot of leaves (tested in section 5). PR #14's own test shows it
   flattening out (81, 80, 55, 26, 14, 16 for 0 → 10 px of blur).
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
0.164954048588, float32 rounding), and later against the app's TypeScript
itself on 13 real frames (`check_against_app.mjs`: largest difference 1e-8).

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
a real hand-held clip. (This first run overlapped another job and its seek
timings are about twice too slow; section 15 has the clean rerun.) Per frame:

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
about 16 s through WebCodecs at 320 px, against about 2 minutes seeking and
scoring at 1024 px the way frames are reached today (clean numbers from
section 15; this run said 4 minutes). These are Chromium numbers, not iPhone
numbers, and only the ratios carry over.

WebCodecs on Safari, from Apple's release notes: video WebCodecs and 2D-only
`OffscreenCanvas` arrived in Safari 16.4; WebCodecs HEVC, which is what an
iPhone records by default, in 17.4. Feeding a `VideoDecoder` needs a
demuxer: `src/lib/mp4.ts` already reads `stts`/`ctts`/`elst`; it would also
need `stsd` (`avcC`/`hvcC`), `stsz`, `stsc`, `stco`/`co64` and `stss`.
`browser/demux.ts` is that, in about 150 lines, and decodes the test clips.

## 7. Compression, and a free hint that didn't work

`bsd_codec.py` ([results](experiments/results/bsd_codec.md)) encodes each BSD
sequence the way a phone would (H.264 and HEVC at bitrates scaled from a
phone's 1080p30 rate, with and without B-frames, plus a starved H.264) and
reruns the window test on the decoded frames at 320 px. The metric doesn't
care: 77–79% in every case against 78% on the lossless frames. The median
prefilter is part of why: blocking and ringing are small-scale.

The same script asks whether the per-frame byte sizes in the MP4 index,
readable without decoding anything, could stand in for sharpness (a frame
with less detail should compress smaller). Ranked within frame type, the
biggest frame in a window removes only 21–24% of a random pick's shortfall.
Not a concept; not even a useful prior. **Dropped.**

## 8. Scoring only the scene the frames share: dropped

`bsd_aligned.py` ([results](experiments/results/bsd_aligned.md)) answers
sequence 044's failure head-on: align every frame in a ±7 window to the
middle one (phase correlation) and score only the region all of them show,
so every frame is judged on the same content. It doesn't help (77% against
78%): in the pans where it would matter, the shared region shrinks to a
median of 8% of the frame, and half the windows have too little to use.
**Dropped**; what survives from it is that comparisons should stay short
(a few frames) when the camera is moving fast.

## 9. A moving subject, a tracking pan, a soft background

`synth_subject.py` ([results](experiments/results/subject.md)) builds
15-frame windows from real BSD textures with drawn-on blur, where only the
subject's sharpness counts:

| | moving subject, steady shot | tracking pan | soft background, shake |
|---|---|---|---|
| whole frame (today) | 62% | 58% | 92% |
| automatic: best 3 tiles | 41% | 74% | 89% |
| automatic: region fixed per window | 50% | 67% | 81% |
| user taps the subject | **70%** | **77%** | 86% |

No automatic region rule wins both subject cases: picking the sharpest tiles
finds the sharp background when the subject is the thing moving. Letting the
user say what must be sharp (a tap) is the only option better than the whole
frame in both subject cases, and costs a little when the whole frame shakes.
So a region score is offered as a user's choice, never on by default.
(Section 20 reruns this with 200 trials per case; the moving-subject gain
above turned out to be noise.)

## 10. Shake or focus: not reliable enough to label

`synth_blurtype.py` ([results](experiments/results/blur_type.md)) measures
the Crété blur along 8 directions: motion blur should smear one direction and
spare the others, defocus smears all. One threshold on the spread labels
synthetic motion vs defocus correctly 75% of the time, and labels 89% of
BSD's clearly shaken frames as shake. Scenes with strong straight lines look
"directional" while sharp. A per-frame label wrong one time in four would
mislead. **Dropped as a label.** The useful version of the same question is
answered by the scan itself: if the score swings frame to frame the softness
is shake and a sharper frame is near; if a whole stretch is uniformly low,
the app can say "nothing sharper within half a second".

## 11. Real hand-held clips, and a correction

`rbv_analyse.py` ([results](experiments/results/handheld.md)) runs the
validated metric over the ten 720p Real-Blurred-Videos clips. A first pass
reported that the middle of a ±7 window was the sharpest frame only 6% of
the time. Looking at the clips showed why that number can't be used: most
are whip pans whose blur grows steadily, so the sharpest frame of any window
sits at its edge, and the picture changes within half a second. The claim was
withdrawn; BSD answers "is there a sharper frame nearby", and on BSD:

- one frame either side: the current frame is within 0.01 SSIM of the
  better neighbour only 45% of the time;
- sharp frames recur: local peaks among the sharpest 40% come a median of
  7 frames apart.

What the clips are good for is resolution. On them, small analysis sizes
agree less with a 1024 px score than on BSD (with the 1024 score as truth,
512 px removes 72% of a random pick's shortfall, 320 px 59%; on BSD, half
size removes 83% against the full-size score). Why isn't settled: these
clips have no ground truth, and in their fast pans the content shifts under
the score, which a larger size may simply track differently. Either way, a
large size is the safer judge on footage like this, and a two-stage pick
closes most of the gap:

| shortlist 3 of 15 at | then confirm at full size | result |
|---|---|---|
| BSD 213 px | 640 px | 78% vs ground truth (79% scoring all at 640) |
| BSD 160 px | 640 px | 75% (71% at 160 alone) |
| clips 512 px | 1024 px | 89% of the 1024 pick's gain |
| clips 320 px | 1024 px | 81% |

So scans run small (320–512 px) and any final pick is confirmed at
1024 px on a shortlist of three.

## 12. How big a gap is worth acting on

A gallery that suggests swapping a frame for a neighbour needs a threshold,
or it will churn on noise. From the BSD scores (`bsd_analyse.py`), for
frames up to 3 apart where one scores higher by at least the gap:

| gap | higher one truly sharper, scored at 640 px | at 320 px |
|---|---|---|
| any | 75% | 76% |
| 3 points | 87% | 85% |
| 5 points | 92% | 88% |
| 8 points | 96% | 93% |

Five points is the threshold the concepts use. It was measured at BSD's
640 px; the lane scores at 320 px (88%), and a swap would be judged at
1024 px on phone footage, where it needs re-tuning on a phone.

## 13. Focus peaking, so the user can see where it's sharp

`peaking.py` ([picture](experiments/results/peaking.jpg)) marks edges that
are steep for their own contrast (slope over the 9 px local range). A fixed
threshold on that ratio means "crisper than about 4 px at 512 px wide",
whatever the contrast. A threshold relative to each frame would light up the
same share of every frame and say nothing about focus. On two neighbouring
frames of a real clip (Real-Blurred-Videos, MIT licence) it marks 4.0% and
10.7% of pixels, and the picture
shows which parts of the soft frame survived. A plain JavaScript version
(`browser/js_costs.mjs`) takes about 11 ms at 512×288.

## 14. A learned blur model: considered, not pursued now

Experimental methods were on the table, so a small learned model (a CNN that
regresses blur from a 320 px frame, trained on blurred/sharp pairs such as
GoPro or BSD's training split) was considered as a replacement for the Crété
pass. Not pursued here, for three reasons:

- In the decision that matters, the classical metric already lands within
  0.01 SSIM of the sharpest frame 77% of the time, and part of the rest is
  ground-truth noise (the sharp twins are a shorter, noisier exposure).
  There is no measurement yet showing a model would close the gap.
- Shipping one costs things this app has avoided: model weights served from
  the app's origin (allowed by the CSP), and either WebAssembly, which needs
  `'wasm-unsafe-eval'` added to `script-src`, or a hand-written JavaScript or
  WebGPU inference path.
- General image-quality models (aesthetic or overall quality scores) answer
  a different question from "which of these near-identical frames is less
  blurred".

It stays an upgrade path: every concept takes a "score this small frame"
function, so a model can replace the Crété pass behind the same interface
if the 320 px pass turns out to be the weak link on real phone footage.

## 15. The benchmarks again, on an idle machine

The first decode benchmark (section 6) ran while a 4-process scoring job
was busy, and its seek timings came out nearly twice too slow (128 ms a frame
at 1024 px instead of 63). WebCodecs timings barely moved. Everything was
rerun with nothing else running and section 6's table is superseded by
[decode_bench.md](experiments/results/decode_bench.md). Per frame, 1080p:

| route | no scoring | scored at 1024 | at 320 |
|---|---|---|---|
| seek (today) | 32 ms | 63 ms | 35 ms |
| seek, clip with B-frames | 64 ms | 105 ms | 72 ms |
| WebCodecs | 2.7 ms | 41 ms | 9.1 ms |
| WebCodecs, clip with B-frames | 3.1 ms | 40 ms | 11 ms |

4K: seek 97 ms at 320 px, WebCodecs 25 ms (drawing a 4K frame small is most
of it). Seeking and scoring at 1024 px, the way frames are reached and
judged today, against WebCodecs at 320 px: about seven times faster at
1080p, ten with B-frames, five at 4K. The "fifteen times" in an earlier
draft of the README came from the contaminated run and was corrected.

## 16. What capture-time scoring costs a batch run

`browser/batch_cost.mjs` builds the real app twice, as it is and with the
score taken out of `capture()`, and drives each through an every-frame run
of 100 frames of 1080p at phone size in headless Chromium, alternating:

| build | ms per frame (3 runs) |
|---|---|
| as it is | 85, 85, 89 |
| no capture-time score | 50, 51, 50 |

The score is 42% of a batch run's time. Any concept that grades from a scan
instead of at capture gets that back.

## 17. Merging frames: the rule, set before the result

The first full tremor run (section 18) showed merging onto the frame you
stopped on (SSIM 0.903) losing to simply moving to the sharpest of the 7
frames (0.958), with a worst case of −0.083. Merging only earns a place if it
improves on concept 1, so the second run merges onto the sharpest frame. This
rule was written before that run's results were read. Concept 6 stays only if
merging onto the sharpest frame:

- beats the sharpest frame alone by at least 0.01 SSIM on average (the
  ground truth's noise floor), in both the lossless and the H.264 tremor runs;
- wins in at least 80% of cases;
- has a worst case no worse than −0.01;
- is not worse than the sharpest frame on BSD's real camera motion.

Failing any one drops it from the concepts.

## 18. Merging frames: built, measured, dropped

`fba.py` ([results](experiments/results/merge.md)) implements Fourier burst
accumulation (Delbracio & Sapiro, IEEE TCI 2015): align the neighbouring
frames tile by tile, then take each spatial frequency mostly from the frames
where it is strongest, since hand tremor smears each frame in a different
direction. Getting it to work at all took three fixes, each found by
testing the pieces separately (a frame merged with copies of itself comes
back exactly; shifted copies come back within 0.4 levels):

- BSD's camera moves 16–127 px between frames at 640 px wide, so every frame
  is smeared the same way and unmatched tiles must be left out; a stricter
  match test (correlation peak and low-pass agreement) made merging fall
  back to the original frame instead of ghosting;
- aligning a blurred frame against a sharp one is unreliable when fine
  detail votes, so alignment uses only coarse detail (below 0.12 cycles per
  pixel), with the match score rescaled so a perfect match still reads 1;
- the first full run lost its 40 minutes of BSD results to a print bug, so
  results are now cached to disk before printing.

Against the rule in section 17, merging onto the sharpest frame:

| | sharpest frame alone | merged onto it | better in | worst change |
|---|---|---|---|---|
| synthetic tremor, lossless | 0.958 | 0.971 (+0.013) | 100% | +0.000 |
| synthetic tremor, phone-rate H.264 | 0.936 | 0.940 (+0.004) | 67% | −0.003 |
| BSD, real camera motion | 0.890 | 0.881 (−0.009) | 18% | |

It passes on clean synthetic frames and fails on the two that look like a
phone's: compressed, and really moving. Merged onto the frame you stopped on
it also made BSD frames worse (0.846 → 0.834), and even a plain average of
aligned frames didn't help (0.842). **Concept 6 is dropped.** The README
lists it under "Tried and dropped" so it isn't proposed again without new
evidence, such as a better aligner (the paper uses feature matching and a
homography) tested on real phone clips.

## 19. A sketch that changed the scan size

`mockup.py` draws concepts 1 and 2 with a real clip's real scores
([sketch](experiments/results/mockup.png)). Drawn first from 320 px scores
with the lane mapped from the clip's 10th to 90th percentile, it showed two
problems:

- the clip ends in 13 badly blurred frames, so the 10th percentile fell
  among them and nearly every other frame hit the top of the lane; the lane
  now maps the clip's lowest to highest score, with at least a 10-point span
  so an evenly sharp clip looks flat;
- at 320 px the steady part of the clip scored in a narrow 58–67 band, and
  the frame-to-frame swings the 1024 px scores showed (33 → 57 between two
  neighbouring frames) mostly vanished. This is the same thing section 11
  measured (on real 720p clips 320 px keeps 59% of the 1024 px pick's gain,
  512 px 72%, and a 512 px shortlist confirmed at 1024 keeps 89%).

So every scan in the concepts moved from 320 to 512 px. It costs 17 ms a
frame instead of 9 at 1080p (a minute of video in about 30 s instead of 16),
and the README says 320 px is the fallback if that proves too slow on a
phone.

## 20. The subject test with enough trials

Section 9's table rested on 40 trials per case, and its tap box was half the
frame's short side while the README described a third. Rerun with 200
trials per case, both box sizes, and a 95% bootstrap interval on each gap
against the whole frame ([results](experiments/results/subject.md)):

| | moving subject, steady shot | tracking pan | soft background, shake |
|---|---|---|---|
| whole frame (today) | 68% | 42% | 94% |
| automatic regions (three rules) | 34–36% | 64–65% | 73–78% |
| tap, box half the short side | 73% (+5, −2 to +12) | 74% (+32, +24 to +41) | 82% (−12) |
| tap, box a third of the short side | 69% (+1, −8 to +9) | **84%** (+42, +34 to +51) | 83% (−11) |

The tap's case is the tracking pan, where it is large and certain. For a
moving subject on a steady shot the earlier +8 points were noise. When the
whole frame shakes, the tap costs about 11 points. Concept 5 now says
exactly that, uses the third-of-the-short-side box, and stays off by
default.

## 21. The owner's real videos: the score doesn't work there

After the write-up was merged, the owner ran the app on their own videos.
The scores across 56 frames were all 54–56, and the frames that look
noticeably sharper or softer weren't distinguishable by them.

Splitting the BSD window test by how different the frames in each window
really are shows why the earlier results looked better than this: 887 of the
1,088 windows had large differences (≥ 0.08 SSIM), where the metric removes
80% of a random pick's shortfall; with moderate differences (0.03–0.08) it
removes 58%. BSD sequences span 24–78 in score; the owner's clip spans 2
points, which rounding to whole numbers flattens further (a third of BSD
windows already tie for the top score after rounding).

So the "today's metric is the best candidate" finding holds for heavy
camera shake only. The README now says so up front, and the concepts are on
hold until a measure is shown to work on real phone clips.

## 22. A test built from the owner's own clip: the rules, set first

The owner sent a clip to test against: 25 s, 416×752 portrait, 24 fps,
H.264 High at 4.8 Mbit/s with B-frames (600 frames: 4 I, 171 P, 425 B).
It is AI-generated, not phone footage: a swirling neon background, then a
dancing cartoon character whose hands, sleeves and hair smear on fast
moves. It is not committed; the scripts take its path.

Today's metric on it spans 53–68 over the clip, but from one frame to the
next it mostly follows the encoder, not blur. Each frame's score minus the
mean of its two neighbours averages +0.65 on P-frames and −0.26 on
B-frames, and that frame-to-frame swing correlates 0.63 with the frame's
size in bytes. The visible softness (a smeared hand two frames before a
crisp one) moves the score less than the frame type does. That is the
owner's 54–56 complaint seen from the other side: the number does move,
just not with what the eye sees.

So any measure has to pass a test where compression varies the way it does
in a real file. The rules, written before any candidate was scored:

**Synthetic set (exact truth, real content, real compression).** Every frame
of the clip gets an added blur level drawn at random from 0, 1, 2 and 3 px,
applied *before* re-encoding the whole 600-frame sequence with the source's
settings (libx264 High, 4.84 Mbit/s, B-frames on, 24 fps), so neighbouring
frames differ in content, frame type and blur, as in a real file. Two
versions: *shake*, a straight motion blur over the whole frame in a random
direction; *subject*, the same blur inside a soft-edged ellipse covering
about a fifth of the frame, held for 12-frame stretches, the rest
untouched. Tests, on the decoded frames:

- *pairs*: every two frames 1–3 apart with different blur levels; the share
  where the less blurred one scores higher (a tie counts half), by level gap;
- *window*: for each ±3 window, how often the top-scoring frame has the
  window's lowest blur level, against chance;
- *frame type*: frames 1–3 apart with the same blur level, one P and one B;
  the share where the P-frame scores higher. A measure blind to compression
  lands near 50%.

**Real labels.** 60 neighbouring pairs (45 from the dance, frames 420–600;
15 from the background-only part, frames 100–380), shown side by side at
2× in a random left/right order and labelled *left sharper*, *right
sharper* or *no visible difference* before any candidate was computed.
Scored on the pairs with a visible difference.

**BSD.** The ±7 window test of section 4, so a new measure can't win here by
losing heavy camera shake.

**Candidates.** Today's metric (with and without its median), Laplacian
variance, Tenengrad, today's metric on the sharpest tenth of 64 px blocks,
and contrast-normalised edge steepness from section 13 (slope over the
local 9 px range at edge pixels), as the share of edge pixels above 0.25
and as a high percentile of the ratio. Parameters may be tuned on the shake
set only; the subject set, the labels and BSD are held out.

**Bar to replace today's metric.** A candidate replaces it only if all hold:

1. pairs at a 1 px gap: at least 5 points above today's metric on both the
   shake and the subject set, and no lower at 2 and 3 px;
2. frame type: 40–60%;
3. real labels: at least 75%, and at least today's metric;
4. BSD window test: removes at least 76% of a random pick's shortfall
   (today: 79%);
5. cost in JavaScript at 1024 px: at most twice today's.

If none clears the bar, the result is reported as it stands and today's
metric stays.

## 23. First results, a compression test, and the rules amended before the held-out run

The first round (`clip_eval.py`, [results](experiments/results/owner_clip.md))
cleared nobody:

- Today's metric picks the visibly sharper frame of a labelled pair 56% of
  the time (25 pairs): chance. 23 of those 25 pairs are two B-frames side by
  side, so this is not the frame-type swing; it simply doesn't see a
  smeared hand. Laplacian variance and today's metric on its sharpest tenth
  of blocks get 80%.
- Shake blur over the whole frame is easy for everyone (89–97% at a 1 px
  gap). Blur over a fifth of the frame is hard for everyone (61–69%).

Two of the section 22 rules turned out to be built on a wrong assumption.

**The frame-type rule compared different pictures.** Its pairs are frames
1–3 apart, so the P-frame and the B-frame show different content, and x264
chooses P-frames by content. `clip_phase.py` holds the picture fixed: the
clip encoded twice with a fixed pattern of three B-frames between P-frames,
the second copy shifted by one frame, so 294 frames are a P-frame in one
file and a B-frame in the other; and a third copy with 1 px of blur on
every frame, frame types matching the first. On the same picture, every
measure that counts detail ranks the P-frame copy higher 80–95% of the
time, today's metric included (88%), and the edge-steepness measures rank
the B-frame copy higher (P above B 21%), though round one showed them near
50%. B-frames really do carry less fine detail, so nothing is blind to
compression; what matters is how big the effect is next to blur. As a share
of the 1 px blur effect on the same frames, it is 0.18 for today's metric
and 0.09–0.11 for gradient and Laplacian-of-Gaussian energy.

**Subject blur at 1 px barely survives the encode.** Decoded, a 1 px subject
frame is 0.985 SSIM to its blurred original and 0.984 to its unblurred one
(`clip_synth.py`'s table), so that column is mostly codec noise.

**The shake clause of rule 1 asked for 98%**, above every candidate measured;
the best is 97%. That is reported as a miss against the rule as written.

**Round two** (`clip_round2.py`) tried gradient and Laplacian-of-Gaussian
energy at four smoothing scales, each summed over the frame and as a mean
of per-region logs, and a band ratio. Chosen on the shake set and the
compression test only, the one pick is **Laplacian-of-Gaussian energy at
σ = 1 px** (log of the mean squared, scale-normalised response): 97% at a
1 px gap and 98% in the ±3 window on shake (today 93%, 93%), compression
effect 0.09 of a 1 px blur (today 0.18). No runner-up is carried, so the
held-out data stays held out.

**Fresh labels.** The section 22 labels have been seen next to round-one
results, and this pick is kin to Laplacian variance, which did well on
them, so they can't confirm it. 90 new dance pairs, (i+1, i+2) and
(i+2, i+3) for the same i, none repeating a section 22 pair, are labelled
blind the same way before the pick is scored on any labels. The decision
uses these, with a bootstrap interval.

**The amended bar.** The pick replaces today's metric if all hold:

1. no worse than today's metric at any gap, and in the ±3 window, on both
   the shake and the subject set;
2. compression effect at most today's (0.18 of a 1 px blur);
3. fresh labels: at least 75%, and above today's metric;
4. BSD ±7 window: removes at least 76% of a random pick's shortfall;
5. cost in JavaScript at 1024 px: at most twice today's.

Both the section 22 rules and these are reported.

## 24. The held-out run: today's metric stays

Run once, after section 23 was committed
([results](experiments/results/owner_clip.md)):

| | today's metric | LoG energy σ = 1 |
|---|---|---|
| shake, pairs at 1 / 2 / 3 px, ±3 window | 93 / 100 / 100%, 93% | 97 / 100 / 100%, 98% |
| subject, pairs at 1 / 2 / 3 px, ±3 window | 64 / 81 / 88%, 63% | 69 / 87 / 91%, 72% |
| compression effect, share of a 1 px blur | 0.18 | 0.09 |
| fresh labels, 30 visible pairs | 80% (clear: 92% of 12) | 80% (clear: 67% of 12) |
| first labels, 25 visible pairs | 56% | 72% |
| BSD ±7 window, shortfall removed | 79% | 61% |

Against section 23's bar it fails two rules: it does not beat today's
metric on the fresh labels (a tie, and worse on the clear pairs), and on
BSD it removes 61% of a random pick's shortfall where the floor is 76%.
Against section 22's rules it fails rules 1 to 4 (its first-set label
score, 72%, is under 75%). **Today's metric stays.**

The BSD loss is the one section 4 measured for Laplacian variance
(55–64%). Four checks on why, none of them a candidate (`clip_bsd.py`):

| on BSD, ±7 window | shortfall removed |
|---|---|
| today's metric | 79% |
| LoG energy σ = 1, the pick | 61% |
| the same after today's 3×3 median (grain?) | 59% |
| LoG σ = 1 over σ = 2, unaffected by contrast (contrast?) | 44% |
| LoG energy σ = 2 / σ = 3 (blur too long for 1 px?) | 61% / 62% |
| second-derivative energy along the weaker axis only (direction?) | 71% |

Not grain, not contrast, not scale: mostly direction. Shake smears one
way; summed over both axes, an energy measure keeps the sharp direction's
detail, while today's metric judges the blurrier axis. A weaker-axis energy
is a lead for a next round, which would need its own held-out data, since
BSD has now been looked at for it.

**Who judged the labels, and two departures from section 22.** All 150
label judgements (60 in section 22's set, 90 in the fresh one) were made by
Claude, the model doing this work, as the only rater, from the crops on
screen. They stand in for the owner's eye and are one rater's view, not
people agreeing. The crops were shown at full size (1×), not at 2× as
section 22 says. Today's score had been computed and printed for every
frame before the first set was labelled (section 22's opening numbers), so
"before any candidate was computed" holds for the other candidates only;
no score was looked at for the labelled pairs before labelling.

What the run showed about testing, which is what carries forward:

- **A label set has to be balanced by frame type.** The two label sets came
  out 56% and 80% for today's metric, not by chance alone: the first was 23
  of 25 pairs of two B-frames, the fresh one 28 of 30 pairs of a P-frame
  beside a B-frame, because both were drawn at fixed offsets from a frame
  number and the encoder's pattern repeats. On the fresh set the B-frame
  was the visibly sharper one 18 times out of 28. A measure that leans to
  P-frames (Laplacian variance) gets 100% where the P-frame is sharper and
  33% where it isn't. Pairs need to be drawn to cover B–B, P-sharper and
  B-sharper in known numbers, and reported split that way.
- **A label set needs more pairs than one clip gives.** With 25–30 visible
  pairs the 95% interval spans about 30 points. Separating 70% from 80%
  needs over 100 visible pairs, which at about one visible difference in
  three pairs is several hundred judged pairs, from more than one clip.
- **Blur must go in before the encode.** Re-encoded with the source's
  settings, 1 px of blur on a fifth of the frame comes out nearly
  indistinguishable from none (SSIM 0.985 against 0.984). Blurring decoded
  frames would have kept it and flattered every measure.
- **The compression test isolates the encoder.** The same picture as a
  P-frame and as a B-frame shows every detail measure ranking the P-frame
  copy higher 80–95% of the time. The useful number is the size of that
  effect against 1 px of blur on the same frames (0.18 for today's
  metric), not its direction.

And about the measure: no single-frame score tried here sees blur on a
fifth of the frame reliably. The best ±3 window pick on the subject set is
73% (chance 29%), against 93–99% when the whole frame is blurred. That is
what the owner's eye picks up in this clip (a smeared hand, a softened face
on a frame two away from a crisp one), and it is the case the section 9
tracking-pan result already pointed at. Comparing the same region across
neighbouring frames, which needs concept 1's frame source, is the next
thing to test; these scripts are the harness for it.

## 25. Most of the owner's clips are AI-generated

The owner says most clips they extract frames from are AI-generated, like
the one in sections 22–24. Three things follow.

**BSD becomes a side check, not a veto.** Generated video has no camera
shake and no sensor noise, and BSD is exactly that: heavy real shake on
noisy frames. Read again without it, section 24's decision stands: the
LoG pick still only ties today's metric on the fresh labels (80% each) and
loses on the clear pairs (67% against 92%).

**What reads as soft in a generated clip is mostly the face.** Of the 25
pairs judged clearly different across both label sets, 22 came down to the
face (eyes warped, a face smeared mid-turn), 2 to a hand and 1 to hair and
hands (the `reason` field in `clip_labels.json` and
`clip_labels_fresh.json`). Generators render a face badly on some frames,
and those frames look worse even where their edges are crisp. A sharpness
score measures how crisp edges are across the frame; it cannot tell a
malformed face from a good one. Picking the best frame of a generated clip
is closer to "is the face rendered properly", which needs a face-aware
measure, not a sharper sharpness score. On device that means a model
served from the app's own origin, and WebAssembly would need
`'wasm-unsafe-eval'` added to the CSP (sections 2 and 14).

**Test material should be generated clips.** Several, from different
generators, with labels balanced by frame type (section 24) and the reason
for each clear call recorded. Phone clips and BSD stay as secondary checks.
The region-by-region comparison across neighbouring frames (section 24)
is still the next thing to try for smeared hands and hair; a face measure
is a separate one.
