# BSD: does the metric find the sharp frame?

Sequences: 015, 028, 044, 069, 080, 107, 120, 129 (BSD 2ms/16ms test split), 1200 frames.
Ground truth: SSIM of each blurred frame to its sharp twin. Produced by `bsd_analyse.py`.

## How much a nearby frame can gain

Mean SSIM shortfall of the frame in the middle of a +/-k window from the sharpest frame in it,
and how often the middle frame is already within 0.01 of the best.

| window | middle frame short by | middle frame already best (within 0.01) |
|---|---|---|
| +/-3 | 0.0549 | 28% |
| +/-7 | 0.0806 | 19% |
| +/-15 | 0.1072 | 15% |

Per-sequence SSIM range (min-max over 150 frames), to show how much blur varies along a clip:

| 015 | 028 | 044 | 069 | 080 | 107 | 120 | 129 |
|---|---|---|---|---|---|---|---|
| 0.62-0.98 | 0.74-0.97 | 0.49-0.98 | 0.85-0.97 | 0.70-0.97 | 0.76-0.98 | 0.66-0.97 | 0.57-0.96 |

## Picking the sharpest frame in a window, at native size (640 px)

"Removed" is the share of a random pick's shortfall that the metric removes (1 = always picks the best).
"Hit" is how often its pick is within 0.01 SSIM of the best.

| metric | +/-3 removed | +/-3 hit | +/-7 removed | +/-7 hit | +/-15 removed | +/-15 hit | pairs right (+/-15, clear) | Spearman within seq (mean / worst) | Spearman pooled |
|---|---|---|---|---|---|---|---|---|---|
| crete | 77% | 77% | 79% | 77% | 76% | 79% | 78.0% | 0.56 / -0.11 | 0.60 |
| crete_raw | 70% | 71% | 71% | 71% | 62% | 64% | 73.8% | 0.47 / -0.02 | 0.49 |
| crete_local | 61% | 60% | 64% | 56% | 59% | 49% | 71.5% | 0.38 / -0.01 | 0.36 |
| lapvar | 59% | 69% | 59% | 67% | 57% | 70% | 68.2% | 0.28 / -0.29 | 0.24 |
| lapvar_med | 57% | 68% | 62% | 68% | 58% | 70% | 67.8% | 0.28 / -0.34 | 0.27 |
| tenengrad | 55% | 67% | 57% | 65% | 57% | 64% | 67.9% | 0.31 / -0.39 | 0.31 |
| tenengrad_med | 55% | 66% | 57% | 64% | 57% | 64% | 68.2% | 0.32 / -0.39 | 0.33 |
| grad_top | 58% | 66% | 63% | 64% | 64% | 66% | 69.4% | 0.36 / -0.22 | 0.43 |
| edge_width | 49% | 57% | 41% | 41% | 27% | 28% | 68.2% | 0.26 / -0.23 | 0.22 |

Clear pairs: frames up to 15 apart whose SSIM differs by at least 0.02 (12618 pairs).

## Analysis size

The same window test (+/-7) with the frame shrunk before scoring. What matters is the analysis size
relative to the field of view: a phone frame shrunk to S px shows the same shake, in pixels, as a
BSD frame shrunk to S px, for the same angle of shake. "bil" shrinks like a canvas drawImage
(four-pixel bilinear, aliases), "box" averages the footprint.

**crete**

| analysis size | removed (bil) | hit (bil) | removed (box) | hit (box) |
|---|---|---|---|---|
| 640 (native) | 79% | 77% | | |
| 320 | 78% | 76% | 78% | 76% |
| 213 | 75% | 72% | 73% | 71% |
| 160 | 71% | 68% | 68% | 66% |
| 107 | 59% | 56% | 55% | 56% |
| 80 | 44% | 44% | 39% | 40% |

**tenengrad_med**

| analysis size | removed (bil) | hit (bil) | removed (box) | hit (box) |
|---|---|---|---|---|
| 640 (native) | 57% | 64% | | |
| 320 | 61% | 62% | 61% | 62% |
| 213 | 57% | 58% | 54% | 57% |
| 160 | 52% | 51% | 50% | 50% |
| 107 | 45% | 47% | 42% | 43% |
| 80 | 39% | 40% | 34% | 36% |

**grad_top**

| analysis size | removed (bil) | hit (bil) | removed (box) | hit (box) |
|---|---|---|---|---|
| 640 (native) | 63% | 64% | | |
| 320 | 63% | 62% | 63% | 62% |
| 213 | 63% | 58% | 63% | 59% |
| 160 | 62% | 57% | 61% | 58% |
| 107 | 56% | 51% | 54% | 50% |
| 80 | 50% | 46% | 45% | 43% |

**lapvar_med**

| analysis size | removed (bil) | hit (bil) | removed (box) | hit (box) |
|---|---|---|---|---|
| 640 (native) | 62% | 68% | | |
| 320 | 63% | 68% | 63% | 68% |
| 213 | 64% | 65% | 64% | 65% |
| 160 | 64% | 62% | 64% | 62% |
| 107 | 61% | 62% | 58% | 55% |
| 80 | 58% | 57% | 53% | 49% |

## Shortlist small, confirm large

Score the window at a small size, keep the best 3 of 15, and choose among those at full size: three
full-size scores per window instead of fifteen.

| shortlist at | removed | hit |
|---|---|---|
| 213 px, confirm at 640 | 78% | 76% |
| 160 px, confirm at 640 | 75% | 75% |
| 107 px, confirm at 640 | 66% | 64% |
| 80 px, confirm at 640 | 60% | 59% |

## How big a gap means "really sharper"?

Frames up to 3 apart (the same picture, near enough); when one scores higher by at least the gap,
how often is it truly sharper? Sets the threshold for suggesting a swap.

| score gap at least | scored at 640 px: higher one truly sharper | pairs | scored at 320 px: higher one truly sharper | pairs |
|---|---|---|---|---|
| 0 points | 75% | 3552 | 76% | 3552 |
| 1 points | 80% | 2685 | 80% | 2812 |
| 2 points | 84% | 2197 | 82% | 2363 |
| 3 points | 87% | 1796 | 85% | 1989 |
| 5 points | 92% | 1269 | 88% | 1466 |
| 8 points | 96% | 832 | 93% | 984 |

