/**
 * How fast can a phone browser get frames in front of a sharpness metric?
 *
 * Three ways to reach every frame of a clip, each followed by the same work:
 * draw the frame at the analysis size, read the pixels back, score them with
 * the app's own metric (src/lib/sharpness.ts).
 *
 *  - seek:      what batch runs do today. Set currentTime to each frame's
 *               centre, wait for `seeked` and the presented frame.
 *  - play:      a second, hidden <video> plays the clip muted, faster than
 *               real time; requestVideoFrameCallback hands over each frame
 *               it presents. Frames the decoder drops are missed.
 *  - webcodecs: demux the file ourselves and feed a VideoDecoder; every frame
 *               comes out, in order, as fast as the decoder goes.
 *
 * Run by run_bench.mjs in headless Chromium. The numbers say how the three
 * compare with each other on one machine, not what an iPhone does.
 */

import { sharpnessScore } from '../../../../src/lib/sharpness.js';
import { demux } from './demux.js';

type Source = HTMLVideoElement | VideoFrame;

interface Scorer {
  score(source: Source, width: number, height: number): number | null;
  readonly drawMs: number;
  readonly scoreMs: number;
}

function makeScorer(edge: number): Scorer {
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!;
  let drawMs = 0;
  let scoreMs = 0;
  return {
    score(source, width, height) {
      if (edge === 0) return null;
      const s = Math.min(1, edge / Math.max(width, height));
      const w = Math.max(1, Math.round(width * s));
      const h = Math.max(1, Math.round(height * s));
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
      }
      const t0 = performance.now();
      ctx.drawImage(source as CanvasImageSource, 0, 0, w, h);
      const pixels = ctx.getImageData(0, 0, w, h);
      const t1 = performance.now();
      const value = sharpnessScore(pixels);
      const t2 = performance.now();
      drawMs += t1 - t0;
      scoreMs += t2 - t1;
      return value;
    },
    get drawMs() {
      return drawMs;
    },
    get scoreMs() {
      return scoreMs;
    },
  };
}

function once(target: EventTarget, type: string): Promise<void> {
  return new Promise((resolve) => target.addEventListener(type, () => resolve(), { once: true }));
}

async function loadVideo(url: string): Promise<HTMLVideoElement> {
  const video = document.createElement('video');
  video.muted = true;
  video.playsInline = true;
  video.preload = 'auto';
  video.src = url;
  document.body.appendChild(video);
  if (video.readyState < 2) {
    const loaded = await Promise.race([
      once(video, 'loadeddata').then(() => true),
      once(video, 'error').then(() => false),
      new Promise<boolean>((resolve) => setTimeout(() => resolve(false), 10000)),
    ]);
    if (!loaded) {
      video.remove();
      throw new Error('this browser cannot play the clip');
    }
  }
  return video;
}

export interface Result {
  readonly mode: string;
  readonly edge: number;
  readonly frames: number;
  readonly totalMs: number;
  readonly perFrameMs: number;
  readonly drawMs: number;
  readonly scoreMs: number;
  readonly note?: string;
}

function finish(mode: string, edge: number, frames: number, totalMs: number, scorer: Scorer, note?: string): Result {
  return {
    mode,
    edge,
    frames,
    totalMs: Math.round(totalMs),
    perFrameMs: Math.round((totalMs / Math.max(1, frames)) * 10) / 10,
    drawMs: Math.round(scorer.drawMs / Math.max(1, frames) * 10) / 10,
    scoreMs: Math.round(scorer.scoreMs / Math.max(1, frames) * 10) / 10,
    ...(note ? { note } : {}),
  };
}

async function benchSeek(url: string, edge: number, frames: number, fps: number): Promise<Result> {
  const video = await loadVideo(url);
  const scorer = makeScorer(edge);
  const t0 = performance.now();
  for (let i = 0; i < frames; i += 1) {
    const target = (i + 0.5) / fps;
    const presented = new Promise<void>((resolve) => {
      const timer = setTimeout(resolve, 250);
      video.requestVideoFrameCallback(() => {
        clearTimeout(timer);
        resolve();
      });
    });
    const seeked = once(video, 'seeked');
    video.currentTime = target;
    await seeked;
    await presented;
    scorer.score(video, video.videoWidth, video.videoHeight);
  }
  const total = performance.now() - t0;
  video.remove();
  return finish('seek', edge, frames, total, scorer);
}

async function benchPlay(url: string, edge: number, rate: number, fps: number): Promise<Result> {
  const video = await loadVideo(url);
  const scorer = makeScorer(edge);
  const seen = new Set<number>();
  const expected = Math.round(video.duration * fps);
  video.playbackRate = rate;
  const t0 = performance.now();
  await new Promise<void>((resolve) => {
    const onFrame = (_now: number, meta: VideoFrameCallbackMetadata): void => {
      seen.add(Math.round(meta.mediaTime * fps * 1000) / 1000);
      scorer.score(video, video.videoWidth, video.videoHeight);
      if (!video.ended) video.requestVideoFrameCallback(onFrame);
    };
    video.requestVideoFrameCallback(onFrame);
    video.addEventListener('ended', () => resolve(), { once: true });
    void video.play();
  });
  const total = performance.now() - t0;
  video.remove();
  return finish(`play x${rate}`, edge, seen.size, total, scorer, `${seen.size} of ${expected} frames seen`);
}

async function benchWebCodecs(url: string, edge: number, frames: number): Promise<Result> {
  const buffer = await (await fetch(url)).arrayBuffer();
  const track = demux(buffer);
  const config: VideoDecoderConfig = {
    codec: track.codec,
    description: track.description,
    codedWidth: track.width,
    codedHeight: track.height,
    optimizeForLatency: false,
  };
  const support = await VideoDecoder.isConfigSupported(config);
  if (!support.supported) {
    return { mode: 'webcodecs', edge, frames: 0, totalMs: 0, perFrameMs: 0, drawMs: 0, scoreMs: 0, note: `unsupported: ${track.codec}` };
  }
  const scorer = makeScorer(edge);
  let decoded = 0;
  const samples = track.samples.slice(0, frames);
  const t0 = performance.now();
  await new Promise<void>((resolve, reject) => {
    const decoder = new VideoDecoder({
      output: (frame) => {
        scorer.score(frame, frame.displayWidth, frame.displayHeight);
        frame.close();
        decoded += 1;
        if (decoded === samples.length) resolve();
      },
      error: (e) => reject(e),
    });
    decoder.configure(config);
    void (async () => {
      for (const s of samples) {
        // Keep the queue short so frames don't pile up in memory.
        while (decoder.decodeQueueSize > 8) await new Promise((r) => setTimeout(r, 0));
        decoder.decode(
          new EncodedVideoChunk({
            type: s.key ? 'key' : 'delta',
            timestamp: Math.round((s.cts / track.timescale) * 1e6),
            data: new Uint8Array(buffer, s.offset, s.size),
          }),
        );
      }
      await decoder.flush();
    })().catch(reject);
  });
  const total = performance.now() - t0;
  return finish('webcodecs', edge, decoded, total, scorer, track.codec);
}

declare global {
  interface Window {
    runBench(spec: { mode: string; url: string; edge: number; frames?: number; rate?: number; fps?: number }): Promise<Result>;
    probe(): Promise<Record<string, unknown>>;
  }
}

window.runBench = async (spec) => {
  const fps = spec.fps ?? 30;
  if (spec.mode === 'seek') return benchSeek(spec.url, spec.edge, spec.frames ?? 60, fps);
  if (spec.mode === 'play') return benchPlay(spec.url, spec.edge, spec.rate ?? 1, fps);
  return benchWebCodecs(spec.url, spec.edge, spec.frames ?? 300);
};

window.probe = async () => {
  const v = document.createElement('video');
  return {
    userAgent: navigator.userAgent,
    h264: v.canPlayType('video/mp4; codecs="avc1.640028"'),
    hevc: v.canPlayType('video/mp4; codecs="hvc1.1.6.L120.90"'),
    webcodecs: typeof VideoDecoder === 'function',
    offscreen2d: typeof OffscreenCanvas === 'function' && !!new OffscreenCanvas(1, 1).getContext('2d'),
    cores: navigator.hardwareConcurrency,
  };
};
