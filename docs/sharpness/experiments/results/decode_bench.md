# Decode routes: how fast frames reach the metric

Headless Chromium 158, 4-core Linux container, software decoding, nothing else running. 300-frame 30 fps clips made from a real hand-held clip (Real-Blurred-Videos 003), upscaled. Produced by `browser/run_bench.mjs`. Per-frame times; "draw+read" is drawing the frame at the analysis size plus `getImageData`; "score" is the app's Crété metric. Seek runs cover the first 60 frames; play and WebCodecs runs the whole clip. These are not iPhone numbers: compare rows, not absolutes.

Browser: `{"userAgent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/158.0.8127.36 Safari/537.36","h264":"probably","hevc":"","webcodecs":true,"offscreen2d":true,"cores":4}`

An earlier run of this benchmark overlapped a 4-process scoring job; its seek times came out nearly twice as slow (128 ms instead of 63 ms at 1024 px) and were replaced by this run.

## 1080p H.264, GOP 30, no B-frames (16 Mbit/s)

| mode | analysis edge | frames | ms/frame | draw+read ms | score ms | note |
|---|---|---|---|---|---|---|
| seek | none | 60 | 31.9 | 0 | 0 |  |
| seek | 1024 | 60 | 63 | 8.6 | 30.8 |  |
| seek | 512 | 60 | 43.2 | 9.7 | 8.2 |  |
| seek | 320 | 60 | 35.4 | 7.4 | 3.4 |  |
| seek | 256 | 60 | 37.2 | 8.4 | 2.4 |  |
| play x1 | none | 299 | 33.5 | 0 | 0 | 299 of 300 frames seen |
| play x2 | none | 238 | 21 | 0 | 0 | 238 of 300 frames seen |
| play x4 | none | 148 | 16.7 | 0 | 0 | 148 of 300 frames seen |
| play x1 | 256 | 299 | 33.5 | 6.8 | 2.3 | 299 of 300 frames seen |
| play x2 | 256 | 246 | 20.3 | 7.1 | 2.3 | 246 of 300 frames seen |
| play x4 | 256 | 145 | 17.2 | 7.3 | 2.3 | 145 of 300 frames seen |
| webcodecs | none | 300 | 2.7 | 0 | 0 | avc1.640028 |
| webcodecs | 1024 | 300 | 40.6 | 9.5 | 30.5 | avc1.640028 |
| webcodecs | 512 | 300 | 16.6 | 8.4 | 7.9 | avc1.640028 |
| webcodecs | 320 | 300 | 9.1 | 5.8 | 3 | avc1.640028 |
| webcodecs | 256 | 300 | 7.9 | 5.6 | 2 | avc1.640028 |

## 1080p H.264, GOP 60 with 2 B-frames (16 Mbit/s)

| mode | analysis edge | frames | ms/frame | draw+read ms | score ms | note |
|---|---|---|---|---|---|---|
| seek | none | 60 | 64.1 | 0 | 0 |  |
| seek | 1024 | 60 | 104.6 | 11.7 | 35.2 |  |
| seek | 512 | 60 | 73.3 | 10.7 | 8.5 |  |
| seek | 320 | 60 | 72 | 9.4 | 3.8 |  |
| seek | 256 | 60 | 65.8 | 8.6 | 2.4 |  |
| play x1 | none | 299 | 33.4 | 0 | 0 | 299 of 300 frames seen |
| play x2 | none | 244 | 20.6 | 0 | 0 | 244 of 300 frames seen |
| play x4 | none | 148 | 16.9 | 0 | 0 | 148 of 300 frames seen |
| play x1 | 256 | 299 | 33.4 | 7.3 | 2.2 | 299 of 300 frames seen |
| play x2 | 256 | 254 | 19.7 | 6.9 | 2.2 | 254 of 300 frames seen |
| play x4 | 256 | 144 | 17.3 | 7.3 | 2.2 | 144 of 300 frames seen |
| webcodecs | none | 300 | 3.1 | 0 | 0 | avc1.640029 |
| webcodecs | 1024 | 300 | 39.9 | 9.5 | 29.9 | avc1.640029 |
| webcodecs | 512 | 300 | 16.6 | 8.7 | 7.6 | avc1.640029 |
| webcodecs | 320 | 300 | 11 | 6.9 | 3.7 | avc1.640029 |
| webcodecs | 256 | 300 | 9.2 | 6.6 | 2.2 | avc1.640029 |

## 2160p (4K) H.264, GOP 30 (45 Mbit/s)

| mode | analysis edge | frames | ms/frame | draw+read ms | score ms | note |
|---|---|---|---|---|---|---|
| seek | none | 60 | 76.9 | 0 | 0 |  |
| seek | 1024 | 60 | 137.7 | 41.4 | 32.2 |  |
| seek | 512 | 60 | 102.5 | 30.6 | 8.1 |  |
| seek | 320 | 60 | 96.8 | 28.6 | 3.4 |  |
| seek | 256 | 60 | 94.3 | 29 | 2.3 |  |
| play x1 | none | 299 | 33.5 | 0 | 0 | 299 of 300 frames seen |
| play x2 | none | 251 | 20.1 | 0 | 0 | 251 of 300 frames seen |
| play x4 | none | 147 | 18 | 0 | 0 | 147 of 300 frames seen |
| play x1 | 256 | 296 | 34 | 23.5 | 2.5 | 296 of 300 frames seen |
| play x2 | 256 | 153 | 33.2 | 29.2 | 2.8 | 153 of 300 frames seen |
| play x4 | 256 | 44 | 61 | 41.7 | 4.4 | 44 of 300 frames seen |
| webcodecs | none | 300 | 6.6 | 0 | 0 | avc1.640033 |
| webcodecs | 1024 | 300 | 64.6 | 32.6 | 31 | avc1.640033 |
| webcodecs | 512 | 300 | 31.8 | 22.9 | 8.2 | avc1.640033 |
| webcodecs | 320 | 300 | 24.9 | 20.7 | 3.5 | avc1.640033 |
| webcodecs | 256 | 300 | 23.4 | 20.4 | 2.3 | avc1.640033 |

## 1080p HEVC

Neither `<video>` nor `VideoDecoder` can decode HEVC in this Chromium build (no hardware decoder on Linux), so HEVC rests on Apple's release notes: WebCodecs HEVC since Safari 17.4.

## A real batch run, with and without the capture-time score

The built app driven at 390×844 by `browser/batch_cost.mjs`: a 100-frame 1080p clip (the first 100 frames of the 1080p clip above), Every frame, Extract, "ms per frame" read from the last-run line. The "no score" build is the same app with the score taken out of `capture()`. Runs alternate between builds.

```
today: Last run: 100 frames in 8.5 s · 85 ms per frame
no score: Last run: 100 frames in 5.0 s · 50 ms per frame
today: Last run: 100 frames in 8.5 s · 85 ms per frame
no score: Last run: 100 frames in 5.1 s · 51 ms per frame
today: Last run: 100 frames in 8.9 s · 89 ms per frame
no score: Last run: 100 frames in 5.0 s · 50 ms per frame
today: 85, 85, 89 ms per frame (mean 86)
no score: 50, 51, 50 ms per frame (mean 50)
```

## JavaScript costs for the merge and focus peaking

`browser/js_costs.mjs` in Node 22 (V8):

```
1080p: 464 tiles, 4640 FFTs, about 4.2 s for 5 frames
4K: 1947 tiles, 19470 FFTs, about 17.6 s for 5 frames
one 128x128 complex 2D FFT: 0.906 ms
focus peaking mask at 512x288: 11.47 ms
```
