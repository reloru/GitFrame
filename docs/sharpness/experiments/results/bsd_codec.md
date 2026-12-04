<!-- 015 done -->
<!-- 028 done -->
<!-- 044 done -->
<!-- 069 done -->
<!-- 080 done -->
<!-- 107 done -->
<!-- 120 done -->
<!-- 129 done -->
# Compression, and frame sizes as a free hint

BSD 2ms/16ms test split, +/-7 frame windows, Crété scored at 320 px. Produced by `bsd_codec.py`.

| frames scored | random pick's shortfall removed | pick within 0.01 SSIM of best |
|---|---|---|
| lossless (PNG) | 78% | 76% |
| H.264, phone-like rate, GOP 30 | 79% | 78% |
| H.264, phone-like rate, GOP 60 with B-frames | 78% | 76% |
| HEVC, phone-like rate | 78% | 78% |
| H.264, starved (a third of the rate) | 77% | 75% |
| no decoding: biggest frame (H.264 sizes) | 24% | 36% |
| no decoding: biggest frame (HEVC sizes) | 21% | 28% |
