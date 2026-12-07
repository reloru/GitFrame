# Sharpness experiments

Everything behind [../README.md](../README.md), reproducible. Nothing here is
part of the app or its build; `npm run lint` covers the `.mjs` and `.ts`
files, nothing else runs in CI.

## Setup

- Python 3 with `numpy`, `scipy` and `Pillow`
- `ffmpeg` and `ffprobe` (with libx264 and libx265)
- `npm ci` in the repo root (esbuild, used to bundle the browser benchmark)
- Playwright's Chromium (`require('playwright')`)

Test material, about 1.4 GB, is not committed:

```bash
python3 -I docs/sharpness/experiments/fetch_data.py DATA
```

It reads two zip archives on the Hugging Face Hub with HTTP range requests
and extracts only what's used: eight test sequences of BSD 2ms/16ms (Zhong
et al., ECCV 2020; blurred frames with sharp twins, 640×480) and the ten
Real-Blurred-Videos clips (MIT, 1280×720).

## Scripts

Python scripts run from this folder (`cd docs/sharpness/experiments`); `.mjs`
from the repo root.

| script | question | output |
|---|---|---|
| `metrics.py` | the app's metric ported to Python, the candidates, SSIM ground truth | (module) |
| `dump_frames.py` + `check_against_app.mjs` | is the port the app's metric? | largest difference on 13 real frames: 9.9e-9 |
| `bsd_scores.py DATA OUT.csv` | every metric, at every size, on every BSD frame | CSV, ~8 min on 4 cores |
| `bsd_analyse.py OUT.csv` | window picks, sizes, shortlist, score gaps | [bsd_metric_validation.md](results/bsd_metric_validation.md) |
| `bsd_aligned.py DATA` | score only the region a window shares | [bsd_aligned.md](results/bsd_aligned.md) |
| `bsd_codec.py DATA WORK` | phone-style compression; frame sizes as a hint | [bsd_codec.md](results/bsd_codec.md) |
| `synth_subject.py DATA` | moving subject, tracking pan, soft background (200 trials per case) | [subject.md](results/subject.md) |
| `synth_blurtype.py DATA` | shake or focus | [blur_type.md](results/blur_type.md) |
| `rbv_analyse.py DATA OUT_DIR` | real hand-held clips | [handheld.md](results/handheld.md) |
| `fba.py DATA [CACHE.json]` | merging neighbouring frames; the cache keeps the results if printing fails | [merge.md](results/merge.md), ~15 min |
| `peaking.py DATA OUT.jpg` | focus peaking picture | [peaking.jpg](results/peaking.jpg) |
| `clip_synth.py CLIP WORK` | known blur on a real clip, added before re-encoding it with its own settings (shake: whole frame; subject: a fifth of it) | `WORK/{shake,subject}.npz`; [owner_clip.md](results/owner_clip.md) |
| `clip_phase.py CLIP WORK` | the same pictures as P-frames and as B-frames, and with 1 px of blur | `WORK/phase.npz` |
| `clip_eval.py CLIP WORK labels.json…` | pairs, ±3 window, frame type, blind labels (`clip_labels.json`, `clip_labels_fresh.json`) | [owner_clip.md](results/owner_clip.md), ~2 min |
| `clip_round2.py WORK` | round two: gradient and LoG energies on the shake set and the compression test | [owner_clip.md](results/owner_clip.md), ~3 min |
| `clip_bsd.py DATA` | BSD ±7 window for today's metric and LoG energy only | [owner_clip.md](results/owner_clip.md) |
| `browser/run_bench.mjs CLIPS clip…` | seek vs hidden video vs WebCodecs, in Chromium | [decode_bench.md](results/decode_bench.md) |
| `browser/batch_cost.mjs CLIP RUNS` | a real batch run with and without the capture-time score | [decode_bench.md](results/decode_bench.md) |
| `browser/js_costs.mjs` | JavaScript FFT and peaking cost | [decode_bench.md](results/decode_bench.md) |

`browser/demux.ts` is a minimal MP4/MOV demuxer (sample table and decoder
configuration) that feeds WebCodecs in the benchmark; it is the shape of
what `src/lib/mp4.ts` would grow into for concept 2.

The benchmark clips are made from Real-Blurred-Videos clip 003:

```bash
ffmpeg -stream_loop 2 -framerate 30 -i DATA/Real-Blurred-Videos/blur_video_003/%04d.png \
  -vf "scale=1920:1080:flags=bicubic,format=yuv420p" -frames:v 300 \
  -c:v libx264 -profile:v high -b:v 16M -maxrate 20M -bufsize 20M -g 30 -bf 0 \
  -movflags +faststart CLIPS/h264_1080.mp4
```

with `-g 60 -bf 2` for `h264_1080_bf.mp4`, `scale=3840:2160 ... -b:v 45M
-preset veryfast` for `h264_2160.mp4`, libx265 at 8 Mbit/s with `-tag:v hvc1`
for `hevc_1080.mp4`, and the first 100 frames of `h264_1080.mp4`
(`-frames:v 100 -c copy`) for `h264_1080_100.mp4`.

## Caveats

- Every timing is headless Chromium or Node on a 4-core Linux container
  with software decoding. Compare rows; don't read them as iPhone numbers.
  Run benchmarks with nothing else busy: an early run overlapped a 4-process
  scoring job and its seek timings came out nearly twice too slow.
- HEVC can't be decoded by this Chromium build; HEVC support on iPhone rests
  on Apple's release notes (WebCodecs HEVC since Safari 17.4).
- BSD's ground truth is SSIM to a sharp twin taken at a shorter exposure,
  so it carries that frame's extra noise; differences under about 0.01 are
  not meaningful.
