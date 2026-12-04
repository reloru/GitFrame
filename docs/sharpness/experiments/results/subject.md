# When only part of the picture matters

Synthetic windows of 15 frames at 320x240, 40 per case, real BSD textures. Produced by `synth_subject.py`.
Each cell: share of a random pick's excess subject blur that the method removes (1 = always the
frame with the sharpest subject; 0 = no better than chance; below 0 = worse than chance).

| method | A: moving subject, steady shot | B: tracking pan | C: soft background, shake |
|---|---|---|---|
| whole frame (today) | 62% | 58% | 92% |
| sharpest 10% of 64 px tiles | 58% | 60% | 84% |
| best 3 tiles (80 px) | 41% | 74% | 89% |
| region fixed per window (4 best tile positions) | 50% | 67% | 81% |
| tap on the subject (120 px box) | 70% | 77% | 86% |
