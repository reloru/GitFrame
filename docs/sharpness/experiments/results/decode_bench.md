# Decode routes: how fast frames reach the metric

Headless Chromium 158, 4-core Linux container, software decoding. 300-frame 30 fps clips made from a real hand-held clip (Real-Blurred-Videos 003), upscaled. Produced by `browser/run_bench.mjs`. Per-frame times; "draw+read" is drawing the frame at the analysis size and `getImageData`; "score" is the app's Crété metric. Seek runs cover the first 60 frames; play and WebCodecs runs the whole clip. These are not iPhone numbers: compare rows, not absolutes.

Browser: `{"userAgent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/158.0.8127.36 Safari/537.36","h264":"probably","hevc":"","webcodecs":true,"offscreen2d":true,"cores":4}`

## 1080p H.264, GOP 30, no B-frames (16 Mbit/s)

| mode | analysis edge | frames | ms/frame | draw+read ms | score ms | note |
|---|---|---|---|---|---|---|
| seek | none | 60 | 55.4 | 0 | 0 |  |
| seek | 1024 | 60 | 127.9 | 20.9 | 62.5 |  |
| seek | 512 | 60 | 54.9 | 13.8 | 8.6 |  |
| seek | 256 | 60 | 33.2 | 7.1 | 2.3 |  |
| play x1 | none | 299 | 33.4 | 0 | 0 | 299 of 300 frames seen |
| play x2 | none | 241 | 20.7 | 0 | 0 | 241 of 300 frames seen |
| play x4 | none | 147 | 16.8 | 0 | 0 | 147 of 300 frames seen |
| play x1 | 256 | 299 | 33.4 | 6.9 | 2.3 | 299 of 300 frames seen |
| play x2 | 256 | 251 | 19.9 | 7.1 | 2.4 | 251 of 300 frames seen |
| play x4 | 256 | 145 | 17.2 | 7.7 | 2.2 | 145 of 300 frames seen |
| webcodecs | none | 300 | 3.2 | 0 | 0 | avc1.640028 |
| webcodecs | 1024 | 300 | 40.7 | 9.1 | 30.9 | avc1.640028 |
| webcodecs | 512 | 300 | 17.5 | 9.3 | 7.9 | avc1.640028 |
| webcodecs | 256 | 300 | 8.7 | 6.2 | 2.2 | avc1.640028 |

## 1080p H.264, GOP 60 with 2 B-frames (16 Mbit/s)

| mode | edge | frames | ms/frame | draw+read ms | score ms | note |
|---|---|---|---|---|---|---|
| seek | none | 60 | 57.6 | 0 | 0 |  |
| seek | 1024 | 60 | 99.3 | 9.8 | 34.2 |  |
| seek | 512 | 60 | 72.5 | 10.5 | 8.4 |  |
| seek | 256 | 60 | 66 | 8.1 | 2.4 |  |
| play x1 | none | 299 | 33.4 | 0 | 0 | 299 of 300 frames seen |
| play x2 | none | 237 | 21.1 | 0 | 0 | 237 of 300 frames seen |
| play x4 | none | 147 | 16.9 | 0 | 0 | 147 of 300 frames seen |
| play x1 | 256 | 299 | 33.4 | 7.3 | 2.3 | 299 of 300 frames seen |
| play x2 | 256 | 256 | 19.6 | 6.9 | 2.4 | 256 of 300 frames seen |
| play x4 | 256 | 147 | 17.1 | 7.6 | 2.2 | 147 of 300 frames seen |
| webcodecs | none | 300 | 2.9 | 0 | 0 | avc1.640029 |
| webcodecs | 1024 | 300 | 40.4 | 8.8 | 31 | avc1.640029 |
| webcodecs | 512 | 300 | 16.9 | 8.6 | 7.9 | avc1.640029 |
| webcodecs | 256 | 300 | 9.2 | 6.6 | 2.2 | avc1.640029 |

## 2160p (4K) H.264, GOP 30 (45 Mbit/s)

| mode | edge | frames | ms/frame | draw+read ms | score ms | note |
|---|---|---|---|---|---|---|
| seek | none | 60 | 93.7 | 0 | 0 |  |
| seek | 1024 | 60 | 147.7 | 45.3 | 31.8 |  |
| seek | 512 | 60 | 118 | 34.5 | 8.5 |  |
| seek | 256 | 60 | 103.7 | 29.9 | 2.5 |  |
| play x1 | none | 299 | 33.5 | 0 | 0 | 299 of 300 frames seen |
| play x2 | none | 248 | 20.4 | 0 | 0 | 248 of 300 frames seen |
| play x4 | none | 147 | 17.5 | 0 | 0 | 147 of 300 frames seen |
| play x1 | 256 | 299 | 33.6 | 20 | 2.3 | 299 of 300 frames seen |
| play x2 | 256 | 190 | 26.3 | 23.2 | 2.4 | 190 of 300 frames seen |
| play x4 | 256 | 49 | 58.2 | 38.2 | 3.2 | 49 of 300 frames seen |
| webcodecs | none | 300 | 6.2 | 0 | 0 | avc1.640033 |
| webcodecs | 1024 | 300 | 65.6 | 34.1 | 30.3 | avc1.640033 |
| webcodecs | 512 | 300 | 37.3 | 27.3 | 8.1 | avc1.640033 |
| webcodecs | 256 | 300 | 28.5 | 24.6 | 2.4 | avc1.640033 |

## 1080p HEVC

Neither `<video>` nor `VideoDecoder` can decode HEVC in this Chromium build (no hardware decoder on Linux), so HEVC rests on Apple's release notes: WebCodecs HEVC since Safari 17.4.
