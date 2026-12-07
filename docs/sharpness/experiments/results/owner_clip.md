# The owner's clip: a test where compression varies as in a real file

The clip: 25 s, 416×752, 24 fps, H.264 High at 4.8 Mbit/s with B-frames,
AI-generated (a swirling neon background, then a dancing cartoon character
whose hands, sleeves and hair smear on fast moves). Not committed. Rules set
before scoring: [process.md](../process.md) sections 22 and 23.

## Today's metric on the clip as it is

Range 52.8–67.7 over the clip. Frame to frame it follows the encoder: each
frame's score minus the mean of its two neighbours averages +0.65 on the 170
P-frames and −0.26 on the 425 B-frames, and correlates 0.63 with the
frame's size in bytes.

## Does the added blur survive the encode? (`clip_synth.py`)

Mean SSIM (luma) of each decoded frame to its blurred original and to its
unblurred original, every fifth frame of each level. Where the two columns
are close, the encoder has erased the difference.

| added blur | shake: to blurred | shake: to unblurred | subject: to blurred | subject: to unblurred |
|---|---|---|---|---|
| 0 px | 0.983 | 0.983 | 0.985 | 0.985 |
| 1 px | 0.985 | 0.979 | 0.985 | 0.984 |
| 2 px | 0.985 | 0.967 | 0.984 | 0.979 |
| 3 px | 0.984 | 0.950 | 0.984 | 0.974 |

Frame types after re-encoding: shake 4 I, 164 P, 432 B; subject 4 I,
167 P, 429 B (the source: 4, 171, 425).

## Round one (`clip_eval.py`)

*Pairs*: frames 1–3 apart with different added blur; share where the less
blurred one scores higher, by gap. *Window*: ±3 window's top-scoring frame
has its lowest blur level (chance in brackets). *P above B*: frames 1–3
apart with the same blur, one P and one B (different pictures; see the
compression test below for the same picture).

### Shake (whole frame)

| measure | 1 px | 2 px | 3 px | ±3 window | P above B |
|---|---|---|---|---|---|
| today (Crété) | 93% | 100% | 100% | 93% (29%) | 73% |
| Crété, no median | 94% | 100% | 100% | 92% | 72% |
| Laplacian variance | 97% | 100% | 100% | 99% | 68% |
| Tenengrad | 95% | 100% | 100% | 97% | 50% |
| Crété, sharpest tenth of blocks | 91% | 99% | 100% | 92% | 66% |
| edge steepness, share ≥ 0.25 | 89% | 98% | 100% | 82% | 47% |
| edge steepness, 90th percentile | 89% | 99% | 100% | 84% | 46% |
| edge steepness, top-contrast mean | 65% | 78% | 84% | 64% | 35% |
| **LoG energy σ = 1 (round two's pick)** | 97% | 100% | 100% | 98% | 55% |

### Subject (a fifth of the frame)

| measure | 1 px | 2 px | 3 px | ±3 window | P above B |
|---|---|---|---|---|---|
| today (Crété) | 64% | 81% | 88% | 63% (29%) | 75% |
| Crété, no median | 61% | 80% | 86% | 63% | 81% |
| Laplacian variance | 65% | 81% | 87% | 72% | 79% |
| Tenengrad | 69% | 87% | 91% | 73% | 62% |
| Crété, sharpest tenth of blocks | 62% | 74% | 77% | 57% | 70% |
| edge steepness, share ≥ 0.25 | 63% | 78% | 84% | 46% | 50% |
| edge steepness, 90th percentile | 63% | 78% | 83% | 44% | 52% |
| edge steepness, top-contrast mean | 53% | 61% | 63% | 40% | 45% |
| **LoG energy σ = 1 (round two's pick)** | 69% | 87% | 91% | 72% | 67% |

The pick's rows were added after round two chose it; the subject set was
held out until then.

## The compression test and round two (`clip_phase.py`, `clip_round2.py`)

The clip encoded with a fixed pattern of three B-frames between P-frames,
and again shifted by one frame: 294 frames are a P-frame in one file and a
B-frame in the other, same picture. A third copy has 1 px of blur on every
frame, frame types matching the first. *P copy above B copy*: share of
those 294 where the P-frame copy scores higher. *Effect ratio*: median size
of that P/B difference over the median 1 px blur effect on the same frames.

| measure | shake, 1 px | shake ±3 window | P copy above B copy | effect ratio |
|---|---|---|---|---|
| today (Crété) | 93% | 93% | 88% | 0.18 |
| Crété, no median | 94% | 92% | 91% | 0.20 |
| Laplacian variance | 97% | 99% | 94% | 0.16 |
| Tenengrad | 95% | 97% | 94% | 0.10 |
| Crété, sharpest tenth of blocks | 91% | 92% | 83% | 0.14 |
| edge steepness, share ≥ 0.25 | 89% | 82% | 21% | 0.23 |
| edge steepness, 90th percentile | 89% | 84% | 21% | 0.23 |
| edge steepness, top-contrast mean | 65% | 64% | 50% | 0.44 |
| gradient energy, unsmoothed | 95% | 97% | 94% | 0.09 |
| gradient energy, unsmoothed, mean of region logs | 86% | 87% | 86% | 0.14 |
| gradient energy, smoothed 0.5 px | 94% | 95% | 94% | 0.09 |
| gradient energy, smoothed 0.5 px, mean of region logs | 85% | 84% | 89% | 0.14 |
| gradient energy, smoothed 1 px | 86% | 88% | 93% | 0.10 |
| gradient energy, smoothed 1 px, mean of region logs | 78% | 74% | 89% | 0.13 |
| gradient energy, smoothed 1.5 px | 79% | 79% | 90% | 0.09 |
| gradient energy, smoothed 1.5 px, mean of region logs | 72% | 68% | 88% | 0.12 |
| LoG energy σ = 0.7 | 97% | 99% | 94% | 0.11 |
| LoG energy σ = 0.7, mean of region logs | 96% | 96% | 80% | 0.16 |
| **LoG energy σ = 1** | 97% | 98% | 94% | 0.09 |
| LoG energy σ = 1, mean of region logs | 92% | 93% | 85% | 0.15 |
| LoG energy σ = 1.5 | 92% | 93% | 95% | 0.10 |
| LoG energy σ = 1.5, mean of region logs | 84% | 83% | 90% | 0.14 |
| LoG energy σ = 2 | 85% | 85% | 92% | 0.10 |
| LoG energy σ = 2, mean of region logs | 77% | 70% | 88% | 0.14 |
| band ratio, LoG σ = 1 over σ = 2 | 96% | 99% | 90% | 0.09 |

## Real labels

Neighbouring pairs from the dance, judged side by side at full size in a
random left/right order before any measure was scored on them. Every
judgement is Claude's (the model doing this work), the only rater: one
rater's view standing in for the owner's eye, not people agreeing. Share where
the measure scores the visibly sharper frame higher; 95% bootstrap interval
in brackets; *clear* is the subset judged clearly, not just slightly,
sharper.

| measure | first set: 25 visible of 60 | clear (13) | fresh set: 30 visible of 90 | clear (12) |
|---|---|---|---|---|
| today (Crété) | 56% [36–76%] | 54% | 80% [67–93%] | 92% |
| Crété, no median | 64% | 69% | 53% | 67% |
| Laplacian variance | 80% | 85% | 60% | 75% |
| Tenengrad | 64% | 69% | 77% | 67% |
| Crété, sharpest tenth of blocks | 80% | 77% | 67% | 75% |
| edge steepness, share ≥ 0.25 | 68% | 69% | 77% | 58% |
| edge steepness, 90th percentile | 68% | 69% | 77% | 58% |
| edge steepness, top-contrast mean | 64% | 54% | 60% | 67% |
| **LoG energy σ = 1** | 72% [52–88%] | 69% | 80% [63–93%] | 67% |

The two sets differ in frame types, not just in pictures, because each was
drawn at fixed offsets from a frame number and the encoder's P/B pattern
repeats at a similar period:

| | first set | fresh set |
|---|---|---|
| B next to B | 23 | 1 |
| B sharper than the P beside it | 1 | 18 |
| P sharper than the B beside it | 1 | 10 |
| P next to P | 0 | 1 |

Split that way:

| measure | first set, B next to B (23) | fresh, B sharper than P (18) | fresh, P sharper than B (10) |
|---|---|---|---|
| today (Crété) | 57% | 72% | 90% |
| Laplacian variance | 83% | 33% | 100% |
| Tenengrad | 65% | 94% | 40% |
| LoG energy σ = 1 | 74% | 94% | 50% |

A measure that leans to P-frames (Laplacian variance) scores 100% where the
P-frame happens to be sharper and 33% where it isn't; the overall figure
depends on the mix the pairs were drawn with.

## BSD (`clip_bsd.py`)

±7 windows over 1,200 BSD frames (heavy real camera shake), 640 px.

| measure | pick within 0.01 SSIM of the sharpest | share of a random pick's shortfall removed |
|---|---|---|
| today (Crété) | 77% | 79% |
| LoG energy σ = 1 | 67% | 61% |

Why the pick loses here; checks, not candidates:

| measure | pick within 0.01 SSIM | shortfall removed |
|---|---|---|
| LoG σ = 1 after today's 3×3 median | 68% | 59% |
| LoG σ = 1 over LoG σ = 2 | 55% | 44% |
| LoG energy σ = 2 | 64% | 61% |
| LoG energy σ = 3 | 62% | 62% |
| second-derivative energy along the weaker axis | 73% | 71% |
