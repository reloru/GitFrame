# Merging neighbouring frames (Fourier burst accumulation)

Produced by `fba.py`. SSIM on luma throughout.

## Synthetic hand tremor

48 sharp BSD frames shrunk to 320 px (which also removes most of their noise) are the clean
scene. Each makes 7 frames: a random shift (1.5 px standard deviation), a random smear of 0-9 px
in any direction, noise of 2 levels; the middle frame is the one asked for. Then the same with the
7 frames through H.264 at a phone-like rate (scaled to 320x240). Each still is compared with the
clean scene where its reference frame sits.

| frames | the middle frame | FBA onto the middle frame | sharpest of the 7 (today's metric) | FBA onto the sharpest |
|---|---|---|---|---|
| lossless | 0.876 | 0.903 | 0.958 | 0.971 |
| H.264, phone-like rate | 0.880 | 0.913 | 0.936 | 0.940 |

| frames | FBA onto the middle: better / worst change | FBA onto the sharpest: better / worst change |
|---|---|---|
| lossless | 83% / -0.083 | 100% / +0.000 |
| H.264, phone-like rate | 94% / -0.001 | 67% / -0.003 |

## Real camera motion (BSD)

BSD 2ms/16ms test split, 120 reference frames (every 10th frame of 8 sequences), 640x480.
Stills built on the reference frame are compared with its sharp twin; stills built on the sharpest
frame within +/-3 with that frame's twin.

| still | mean SSIM | better than its base frame | tiles merged |
|---|---|---|---|
| the reference frame as captured | 0.846 | | |
| the reference frame, sharpened (unsharp mask) | 0.833 | 0% | |
| plain average of +/-2 aligned frames | 0.842 | 52% | |
| FBA of +/-2 onto the reference | 0.834 | 40% | 75% |
| FBA of +/-3 onto the reference | 0.827 | 32% | 70% |
| the sharpest frame within +/-3 (today's metric) | 0.890 | 76% vs the reference | |
| FBA of the same 7 frames onto that sharpest frame | 0.881 | 18% vs that frame | 62% |

PSNR: reference 27.86 dB, FBA +/-2 27.03 dB, FBA +/-3 26.66 dB.
