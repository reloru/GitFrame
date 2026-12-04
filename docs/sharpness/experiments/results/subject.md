# When only part of the picture matters

Synthetic windows of 15 frames at 320x240, 200 per case, real BSD textures. Produced by `synth_subject.py`.
Each cell: share of a random pick's excess subject blur that the method removes (1 = always the
frame with the sharpest subject; 0 = no better than chance; below 0 = worse than chance).

| method | A: moving subject, steady shot | B: tracking pan | C: soft background, shake |
|---|---|---|---|
| whole frame (today) | 68% | 42% | 94% |
| sharpest 10% of 64 px tiles | 34% | 64% | 73% |
| best 3 tiles (80 px) | 34% | 65% | 77% |
| region fixed per window (4 best tile positions) | 36% | 64% | 78% |
| tap on the subject, box half the short side (120 px) | 73% | 74% | 82% |
| tap on the subject, box a third of the short side (80 px) | 69% | 84% | 83% |

Gap between a tap and the whole frame, with a 95% bootstrap interval over trials:

| tap box | A | B | C |
|---|---|---|---|
| box half the short side (120 px) | +5% (-2% to +12%) | +32% (+24% to +41%) | -12% (-18% to -7%) |
| box a third of the short side (80 px) | +1% (-8% to +9%) | +42% (+34% to +51%) | -11% (-16% to -6%) |
