<!-- 015: 15 -->
<!-- 028: 30 -->
<!-- 044: 45 -->
<!-- 069: 60 -->
<!-- 080: 75 -->
<!-- 107: 90 -->
<!-- 120: 105 -->
<!-- 129: 120 -->
# Merging neighbouring frames (Fourier burst accumulation)

## Synthetic hand tremor

48 sharp BSD frames shrunk to 320 px (which also removes most of their noise) are the clean
scene. Each makes 7 frames: a random shift (1.5 px standard deviation), a random smear of 0-9 px
in any direction, noise of 2 levels; the middle frame is the one asked for. Then the same with the
7 frames through H.264 at a phone-like rate (scaled to 320x240). SSIM against the clean scene.

| frames | the middle frame | sharpest of the 7 by today's metric | FBA of all 7 | FBA better than the middle frame | worst change | tiles merged |
|---|---|---|---|---|---|---|
| lossless | 0.876 | 0.958 | 0.903 | 83% | -0.083 | 97% |
| H.264, phone-like rate | 0.880 | 0.936 | 0.913 | 94% | -0.001 | 100% |

## Real camera motion (BSD)

BSD 2ms/16ms test split, 120 reference frames (every 10th frame of 8 sequences), 640x480.
Each still is compared with the sharp twin of the reference frame: SSIM on luma. Produced by `fba.py`.

| still | mean SSIM | change vs the frame itself | better than the frame itself |
|---|---|---|---|
