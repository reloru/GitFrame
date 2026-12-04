# Shake or focus?

200 sharp BSD frames at 320 px, half given motion blur (4-12 px, any angle), half defocus
(disk, radius 1.5-3.5 px). Feature: spread of the Crété blur measured along 8 directions, (max - min) / mean.
Produced by `synth_blurtype.py`.

- Whole-frame score drop: motion 20.3 points, defocus 17.6 points on average.
- Directional spread: motion median 0.44, defocus median 0.27.
- One threshold (0.40, set on half the frames) labels the other half correctly **75%** of the time.

Real BSD frames (camera shake):

- clearly blurred (SSIM < 0.85, 36 frames): median spread 0.55, 89% labelled shake;
- near-sharp (SSIM > 0.95, 17 frames): median spread 0.34.
