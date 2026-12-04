# Real hand-held clips

Real-Blurred-Videos (MIT), ten 1280x720 clips of 100 frames. Crété score; the "1024" column is
what the app measures today. Produced by `rbv_analyse.py`.

| clip | score range | median change frame to frame | spread (10th-90th percentile) |
|---|---|---|---|
| blur_video_001 | 27-56 | 2.4 | 16.1 |
| blur_video_002 | 30-55 | 2.6 | 15.4 |
| blur_video_003 | 25-59 | 2.6 | 19.7 |
| blur_video_004 | 26-61 | 3.0 | 17.6 |
| blur_video_005 | 33-55 | 2.0 | 15.2 |
| blur_video_006 | 31-58 | 5.3 | 21.4 |
| blur_video_007 | 27-48 | 1.7 | 9.5 |
| blur_video_008 | 26-55 | 2.5 | 12.4 |
| blur_video_009 | 27-54 | 3.5 | 16.1 |
| blur_video_010 | 28-53 | 2.2 | 14.0 |

Most of these clips are whip pans whose blur grows as they go, so the score trends rather than
swings, and the picture changes within half a second. That makes them a poor test of "is there a
sharper frame nearby" (in a steady ramp the sharpest frame of any window sits at its edge); BSD
answers that. They are used here for resolution and for real hand-held compression and blur.

## Does a small analysis size pick the same frame?

Against the pick at 1024 px, in the same +/-7 windows. "Shortfall removed" treats the 1024 score as
the truth and asks how much of a random pick's shortfall the smaller size removes. Exact agreement
understates small sizes: on BSD, 320 px and 640 px pick the same frame only 51% of the time while
landing equally close to the truly sharpest frame, because neighbouring frames are often equally sharp.

| analysis size | same frame | within 1 point of the 1024 pick | shortfall removed (1024 as truth) |
|---|---|---|---|
| 512 | 43% | 52% | 72% |
| 320 | 37% | 44% | 59% |
| 256 | 34% | 42% | 54% |
| 160 | 25% | 30% | 34% |

## Shortlist small, confirm at 1024

Keep the best 3 of the 15 frames by the small score, then choose among them at 1024 px.

| shortlist at | the 1024 pick is on the shortlist | shortfall removed (1024 as truth) |
|---|---|---|
| 512 | 67% | 89% |
| 320 | 56% | 81% |
| 256 | 52% | 77% |
| 160 | 42% | 67% |

![Three clips as a sharpness lane would draw them](lanes.png)

Scores of frames from Real-Blurred-Videos (Hugging Face dataset FrankZhou01/Real-Blurred-Videos), MIT licence.

![A frame (left) and a frame at most 3 away showing nearly the same picture (right), centre crops at full size](handheld_nearby.jpg)

Frames from Real-Blurred-Videos (Hugging Face dataset FrankZhou01/Real-Blurred-Videos), MIT licence.
