<!-- 015 done -->
<!-- 028 done -->
<!-- 044 done -->
<!-- 069 done -->
<!-- 080 done -->
<!-- 107 done -->
<!-- 120 done -->
<!-- 129 done -->
# Scoring only the scene every frame in the window shares

BSD 2ms/16ms test split, +/-7 frame windows, scored at 320 px. Produced by `bsd_aligned.py`.

| method | random pick's shortfall removed | pick within 0.01 SSIM of best |
|---|---|---|
| whole frame (today) | 78% | 76% |
| shared region only | 77% | 74% |

Shared region: median 8% of the frame; 47% of windows had too little and fell back to whole frames.
