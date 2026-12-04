# Sharpness, reimagined

Six directions the sharpness feature can take, each one we would build, each
resting on measurements made for this write-up. How they were reached, in
order, including what was tried and dropped: [process.md](process.md). The
scripts and raw tables: [experiments/](experiments/README.md).

## What the measurements say

Today every captured frame gets one whole-picture blur score (Crété et al.,
2007) as it is captured; the tile shows the number and the gallery can sort
by it. Tested against real camera-shake video where every blurred frame has
a sharp twin (BSD, Zhong et al. 2020):

- **The metric is good at one job: picking the sharpest of a few
  neighbouring frames.** In a ±7-frame window it picks a frame within 0.01
  SSIM of the sharpest 77% of the time and removes 79% of a random pick's
  shortfall. The textbook focus measures (Laplacian variance, Tenengrad,
  strongest gradients) remove 55–64%. Phone-rate H.264 and HEVC don't change
  this (77–79%).
- **That job is worth doing.** The frame you stopped on is the sharpest of
  its ±7 neighbours only 19% of the time; even against the frame either side
  of it, only 45%. Sharp frames recur about every 7 frames (median).
- **The number is meaningless across scenes.** The blurriest tenth of one
  sequence scores 52, above the sharpest tenth of another (48). Over a
  whole clip the score tracks content as much as blur (rank correlation
  0.56 on average, −0.11 in a fast pan).
- **It can run small.** Scored at 320 px instead of 1024, it loses almost
  nothing on BSD (78% vs 79%). Real 720p footage carries finer blur, so a
  final pick is confirmed at 1024 px on a shortlist of three: 81–89% of
  the full-size pick's gain for under a third of the scoring time.
- **Frames can reach it about seven times faster.** Today a frame is reached
  by seeking and scored at 1024 px: 63 ms a frame in headless Chromium on a
  1080p clip, 105 ms when the clip has B-frames. Decoding with WebCodecs and
  scoring at 320 px: 9 ms (11 with B-frames). Safari has had WebCodecs since 16.4 (HEVC since
  17.4).
- **Whole-frame scoring fails when only the subject matters.** For a moving
  subject on a steady shot, or a tracking pan, letting the user tap the
  subject beats the whole frame (70% vs 62%, 77% vs 58%); no automatic
  region rule did.

So the feature should stop grading frames in isolation after the fact, and
start **pointing at the sharp frame before you grab it**, comparing only
frames that show the same picture.

## The concepts

Each is written to the same template: what the user sees; when grading
happens (at capture, from a scan before capture, or deferred and relative);
method and the measurement behind it; decoder, memory and cost; fit with the
app's rules; build plan; risks and how it degrades. Costs are headless
Chromium on a 4-core container unless marked; only ratios carry over to an
iPhone.

### 1. Sharpest nearby

**What the user sees.** A button beside Grab: *Find sharpest*. Tapping it
looks at the frames around the playhead and moves to the sharpest one. A
strip of 15 small bars appears above the transport, one per frame, tallest
for the sharpest, the current frame outlined; tap a bar to go to that frame.
If the frame on screen is already the best, it says so ("Sharpest within
half a second"). Grab then works as today. A long-press on Grab does both
in one go: find the sharpest nearby and grab it.

**When grading happens.** Before capture, on demand. The scores are kept
for the session (frame index → score), so a second tap nearby reuses them.

**Method.** Window of ±0.25 s, clamped to ±3…±15 frames (±7 at 30 fps),
over the clip's `FrameTimeline`. Score every frame in it at 320 px with
today's metric; keep the best three; rescore those at 1024 px; pick the
best. On BSD, scoring at 320 px picks a frame within 0.01 SSIM of the
truly sharpest 76% of the time; the frame you stopped on is that close 19%
of the time. The shortlist step keeps the 1024 px judgement where 320 px
alone is less sure (on real 720p clips, 81% of the 1024 pick's gain against
59% without it).

**Decoder, memory, cost.** The visible `<video>` can't be used: the user is
looking at it. Two routes, chosen at run time:

- WebCodecs where the browser has it and the file is MP4/MOV: decode from
  the keyframe before the window to its end (up to one keyframe interval
  plus 15 frames; 45 frames for a 1-second interval at 30 fps) at about 3 ms
  a frame, score 15 at 320 px (9 ms each) and
  three at 1024 (40 ms each). About 0.4 s in Chromium.
- Otherwise a second, hidden `<video>` on the same object URL, seeking to
  the 15 frame centres (35 ms each scored at 320 px, 72 ms with B-frames)
  and back to three of them for the 1024 px score: 0.7–1.4 s in Chromium.

Memory: a handful of numbers; the frames themselves are never kept.

**Fit.** Seeks go to frame centres from the `FrameTimeline`. If the sharpest
frame is already in the gallery, its bar carries the gallery check and Grab
follows today's rule (moves on). The tap that starts it calls `wake()`
synchronously first. Nothing is stored.

**Build plan.**
- `src/lib/nearby.ts` (pure): the window for a frame index and fps, the
  shortlist rule, the score cache keyed by video and frame index.
- `src/app/scanner.ts`: a `FrameSource` interface (`frames(indices)` yields
  small RGBA images) with a WebCodecs implementation and a hidden-video
  implementation, both behind the same narrow-interface style as
  `extractor.ts`, so tests use a fake source.
- UI: the button, the bar strip, long-press on Grab.
- Tests: window clamping at the clip's ends and at 24–240 fps; shortlist
  choice; the cached path; a fake source with known scores driving the UI.

**Risks.** A second video decoder on iOS costs memory while it runs; it is
created for the scan and released (`src` cleared, `load()`) right after. A
hidden video that has never played may not draw on iOS Safari, the same
problem `wake()` solves for the main video; the hidden one gets the same muted
play-and-pause, started inside the tap. Neither can be tested here. In
a fast pan the frames in the window show different pictures and the score
partly follows content; the window is short (half a second) to limit that,
and the bars make the choice visible rather than silent.

### 2. Sharpness lane

**What the user sees.** Once a video loads, a thin lane under the scrubber
fills in, left to right, with the clip's sharpness: tall where frames are
sharp, low where they're soft, coloured relative to this clip only. Small
ticks mark sharp moments (local peaks). Letting go of the scrubber snaps to
the sharpest frame within ±3 frames of where it was released (on by
default; a setting turns it off). Concept 1 becomes instant wherever the
lane has been filled.

**When grading happens.** A scan before capture: every frame, at 320 px,
in the background.

**Method.** Today's metric on every frame. Shown relative to the clip
(10th to 90th percentile mapped to the lane's height), never as a number,
because absolute scores don't compare across scenes. Ticks are local maxima
over ±3 frames that stand at least 5 points above the lowest frame around
them (on BSD, scored at 320 px as the lane is, a 5-point gap between frames
up to 3 apart means the higher one is truly sharper 88% of the time).

**Decoder, memory, cost.** WebCodecs in a dedicated Web Worker: the worker
demuxes, decodes, draws each `VideoFrame` small on an `OffscreenCanvas` (2D
`OffscreenCanvas` since Safari 16.4) and posts back one number per frame.
The CSP already allows a same-origin worker script; no CSP change. Safari's
documentation doesn't say, version by version, whether `VideoDecoder` and
drawing a `VideoFrame` both work inside a worker, so the worker checks for
itself and, if either is missing, the scan runs on the main thread in short
slices, yielding between frames as batch runs already do. Cost per frame at
320 px: 9 ms at 1080p, 25 ms at 4K (where drawing the big frame small
dominates); a minute of 1080p30 in about 16 s, of 4K30 in about 45 s,
scanned outward from the playhead so the part being looked at fills first.
Memory: 4 bytes a frame (7 KB for a minute at 30 fps). A clip the demuxer can't read
(fragmented MP4, WebM) or a browser without WebCodecs gets no lane; nothing
else depends on it.

**Fit.** Frame `k` of the lane is the `k`-th frame in presentation order of
the same table `readFrameTiming` builds, including the `trimmed` layout that
`ui.ts` switches to on Chromium. Paused while the page is hidden (a browser
may take a decoder back from a background page) and resumed from the last
keyframe. Nothing stored: the scores go when the video does.

**Build plan.**
- Extend `src/lib/mp4.ts` with the sample table: `stsd` (`avcC`/`hvcC` and
  the codec string), `stsz`, `stsc`, `stco`/`co64`, `stss`.
  `experiments/browser/demux.ts` is a working 150-line version.
- `src/app/scan-worker.ts`, built by `scripts/build.mjs` as a second entry,
  and a small message protocol (start, progress, scores, stop).
- `src/lib/lane.ts` (pure): normalisation, peak picking, snap target.
- UI: the lane under `#scrub`, ticks, snap on release.
- Tests: demuxer against the six fixtures (sample count equals `frames`,
  keyframes, codec strings); lane maths; scan scheduling order; the worker
  protocol with a fake decoder.

**Risks.** Battery: a full scan decodes the clip once, like playing it at a
few times speed; long clips scan with a stride first (every third frame),
then fill in. HDR (10-bit HEVC) frames drawn to an sRGB canvas are tone
mapped by the browser; the score is a ratio and should be unaffected, but
it needs checking on an iPhone. Behaviour on iOS can't be tested here.

### 3. Sharpest in each step

**What the user sees.** In *Extract many frames*, a switch: *Take the
sharpest frame in each step*. With it on, "every 1 s" means "the sharpest
frame of each second", and "24 frames total" means "the sharpest frame of
each 24th of the range". The plan line says so ("24 frames, each the
sharpest of its step"). A second new mode, *Best N*, picks the N sharpest
frames in the range with at least half a second between any two.

**When grading happens.** Before capture: the plan is built from scores, so
only the winners are encoded.

**Method.** Within each step, the frame with the best 320 px score;
shortlist three, confirm at 1024 px. Steps of a second are wider than
the ±7 window the metric was validated on; on BSD the ±15 window still
removes 76% of a random pick's shortfall. *Best N* is the same scores with
non-maximum suppression.

**Decoder, memory, cost.** From the lane when it's filled: free, and the run
costs exactly what it costs today. Without the lane, the steps are scanned
first with the concept 1 source: every frame of the range at about 9 ms
(WebCodecs) or 35–72 ms (hidden video). The 300-frame cap applies to outputs,
not to frames looked at.

**Fit.** Plan times are frame centres. A step whose winner is already in the
gallery counts as done (no second copy). Export numbering stays in time
order. The run's progress sheet shows the scan, then the captures.

**Build plan.**
- `buildPlan` gains `pick: 'first' | 'sharpest'` and a `scores` lookup;
  *Best N* is `buildBestPlan(timeline, scores, n, minGap)`. Pure, tested
  with synthetic score arrays (ties, gaps, steps smaller than a frame).
- `runExtraction` scans missing scores before the plan is fixed.

**Risks.** In a fast pan the sharpest frame of a second may be the one with
more texture rather than less blur; the switch is off by default and the
plan line says what it does.

### 4. A gallery that improves itself

**What the user sees.** The number badge goes. Instead:

- A small mark on a tile when a clearly sharper version of the same picture
  is one to three frames away, and a gallery action *Swap in sharper frames
  (3)*. Swapping replaces those frames with their sharper neighbours; undo
  brings the originals back.
- Frames of the same moment (an every-frame run, or several grabs within
  half a second showing the same picture) are grouped; the best of each
  group gets a star. *Keep the best of each moment* selects the rest for
  deletion, through the usual undo.
- The order switch becomes *Time / Best of each moment* (a filter), because
  "sharpest first" across different scenes sorts by scenery.

**When grading happens.** Deferred and relative: when a frame enters the
gallery its ±3 neighbours are scored (or read from the lane), and a group's
star is recomputed whenever a frame joins or leaves it. No frame has a
score of its own anyone sees.

**Method.** A neighbour counts as "clearly sharper" at a gap of at least 5
points: on BSD, scored at its native 640 px, between frames up to 3 apart,
the higher one is truly sharper 92% of the time at that gap (75% at any
gap). The app would score at 1024 px on phone footage, where the same
threshold needs re-tuning on a phone. Groups join
frames at most half a second apart whose 64 px thumbnails correlate above
0.9 (where the real clips' frames looked like the same picture; a value to
tune on a phone); within a group the window test applies directly (77%).

**Decoder, memory, cost.** Six extra frames per grabbed frame at 320 px and
up to three at 1024, through the concept 1 source, in the background after
the grab; nothing extra when the lane is filled.

**Fit.** Swaps never touch a frame already saved or shared (its file name and
the user's copy would no longer match) and never create a duplicate. A
swapped frame takes the new frame's time, index and name. `store.take` and
the undo bar handle both actions.

**Build plan.**
- `src/lib/moments.ts` (pure): grouping, best-of-group, swap candidates.
- Store: a `replace(id, frame)` that keeps selection and order.
- UI: the tile mark, the two actions, the filter.
- Tests: grouping across videos, ties, a swap target already in the
  gallery, saved frames left alone, undo of a swap.

**Risks.** A user may have grabbed a frame for its expression, not its
sharpness: nothing ever changes without a tap, and undo covers the tap.

### 5. You choose what must be sharp

**What the user sees.** Two things.

- *Focus check*: a toggle in the viewer (and on the paused video) that
  outlines the sharp parts of the frame in colour, like a camera's focus
  peaking, so you can see whether the face, not the background, is sharp.
- *Sharp here*: tap a spot on the paused video to put a small target on it.
  Every sharpness decision (concepts 1–4) then judges the area around that
  spot, followed across frames as the camera moves. Tap the target to clear
  it and go back to the whole frame.

**When grading happens.** Whenever the concept using it grades, restricted
to the region; the target lasts for the video in memory.

**Method.** A box a third of the frame's short side, centred on the tap,
scored with today's metric. In synthetic windows built from real textures,
it picks the frame with the sharpest subject better than the whole frame
does for a moving subject on a steady shot (70% vs 62%) and a tracking pan
(77% vs 58%), and slightly worse when the whole frame shakes (86% vs 92%),
so it is never on by default. Picking regions automatically was tried and
failed (the sharpest tiles are the steady background when the subject is
what moves: 41%). The target is carried from frame to frame by phase
correlation on 128 px copies, as in `experiments/bsd_aligned.py`.
Peaking marks edges that are steep for their own contrast (slope over the
9 px local range above a fixed 0.25, i.e. crisper than about 4 px at 512 px
wide), so a soft frame lights up less than a sharp one instead of the same
share of every frame ([picture](experiments/results/peaking.jpg): 4.0% vs
10.7% of pixels on two neighbouring frames of a Real-Blurred-Videos clip,
MIT licence). About 11 ms at 512×288 in plain
JavaScript.

**Decoder, memory, cost.** None of its own: a smaller region is cheaper to
score than a whole frame.

**Fit.** The target is in video coordinates, so it survives the layout
changing. It doesn't affect what is captured or saved.

**Build plan.** `src/lib/region.ts` (box from a tap, clamped; carrying it
by a shift); a `region` option on the scorer; the overlay; the viewer
toggle. Tests: boxes at the frame's edges, carried boxes leaving the frame
(fall back to whole frame), the overlay drawn only when on.

**Risks.** The tracked box drifts off a subject that moves differently from
the camera; when it leaves the frame or the correlation is weak, scoring
falls back to the whole frame and the target dims.

### 6. Enhance: merge neighbouring frames

**What the user sees.** In the viewer, *Enhance* on a frame. The app merges
it with its neighbours into one still, shows a before/after slider, and on
*Keep* swaps the merged still in for the frame (undo brings the original
back). Where the neighbours don't line up, it says "Too much movement to
merge here" and changes nothing.

**When grading happens.** Not a grade any more: sharpness becomes something
the app does to a frame.

**Method.** Fourier burst accumulation (Delbracio & Sapiro, IEEE TCI 2015).
Hand tremor smears each frame in a different direction, and in each frame
the detail across its smear survives; after aligning the frames tile by
tile, the merge takes each spatial frequency mostly from the frames where
it is strongest. Two changes made it work here: alignment uses only coarse
detail (differently blurred frames disagree on fine detail even when
aligned), and a tile that doesn't match the reference after alignment is
left out, so the merge falls back to the original frame instead of
ghosting. Results: PENDING_MERGE_RESULTS

**Decoder, memory, cost.** The neighbours are needed at full size: six
seeks (or a WebCodecs GOP decode). Merged on luma, with colour from the
original frame. A plain JavaScript FFT costs 0.9 ms per 128 px tile, so 5
frames at 1080p take about 4 s on one thread; real-input FFTs halve that
and Web Workers split it across cores (roughly 1–2 s); 4K is four times
the work and is offered with ±1 neighbour only. Memory: one byte of luma
per pixel per frame (14 MB for 7 frames at 1080p).

**Fit.** The merged still replaces the frame it came from, keeping the
gallery's one-copy-per-frame rule; it carries the original's time and name
with "-merged" added. Never automatic.

**Build plan.** `src/lib/fft.ts` (radix-2, real input), `src/lib/merge.ts`
(tiling, alignment, consistency gate, weights; pure and tested on synthetic
shifted and smeared images with known answers, as `fba.py` does),
`src/app/merge-worker.ts`, the viewer action and slider.

**Risks.** The most experimental of the six. Moving subjects are left
unmerged tile by tile, so a still can be partly merged; seams are hidden by
the overlapping windows. A JavaScript FFT may be too slow on older phones;
WebGPU (in Safari 26) is the upgrade path.

## Shared foundation

Concepts 1–4 share one piece: a frame source that hands over small RGBA
copies of chosen frames without touching the visible video, with a
WebCodecs path (needs the demuxer, in a worker for whole-clip scans) and a
hidden-video path. Built once, under concept 1, and reused.

## What happens to today's badge and sort

Under any of these the number on the tile goes, for the reason in the second
finding above. The *Sharpest first* sort goes with it, replaced by concept
4's filter if that is built. Capture-time scoring stays only as the source
of a frame's score where no scan exists, so `capture()` keeps computing it
until concept 2 makes it redundant. Then it comes out of the batch-run path,
and that alone makes batch runs about 1.7 times faster: the real app,
driven in headless Chromium on 100 frames of 1080p, took 86 ms a frame as it
is and 50 ms with the score taken out of `capture()`.

## Suggested order

1. **Sharpest nearby**, with the shared frame source (hidden-video path
   first, WebCodecs second). The biggest gain for the work, and every
   later concept reuses it.
2. **Gallery that improves itself**: same source, no new decoding.
3. **Sharpness lane**: the demuxer and worker; makes 1 and 2 instant.
4. **Sharpest in each step**: small once the lane exists.
5. **You choose what must be sharp**: a modifier on all of the above.
6. **Enhance**: independent, the most experimental, the most visible.

## Evidence

| question | result |
|---|---|
| Does the metric pick the sharp frame? Which metric? What size? | [bsd_metric_validation.md](experiments/results/bsd_metric_validation.md) |
| Does compression change it? Do frame sizes help? | [bsd_codec.md](experiments/results/bsd_codec.md) |
| Scoring only the shared region | [bsd_aligned.md](experiments/results/bsd_aligned.md) |
| Subject vs whole frame | [subject.md](experiments/results/subject.md) |
| Shake or focus | [blur_type.md](experiments/results/blur_type.md) |
| Real hand-held clips | [handheld.md](experiments/results/handheld.md) |
| Decode routes and their cost; batch runs without the capture-time score; JavaScript costs | [decode_bench.md](experiments/results/decode_bench.md) |
| What a lane looks like on real clips | [lanes.png](experiments/results/lanes.png) |
| Focus peaking on two neighbouring frames | [peaking.jpg](experiments/results/peaking.jpg) |
| Merging frames | [merge.md](experiments/results/merge.md) |
