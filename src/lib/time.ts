/** Time and frame-rate helpers. Pure functions, no DOM. */

/** Clamp `value` into the inclusive range [min, max]. */
export function clamp(value: number, min: number, max: number): number {
  if (Number.isNaN(value)) return min;
  if (value < min) return min;
  if (value > max) return max;
  return value;
}

/** True when `value` is a real, finite, non-negative number. */
export function isUsableTime(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0;
}

function pad(value: number, width: number): string {
  return Math.floor(value).toString().padStart(width, '0');
}

/**
 * Format seconds as `M:SS.mmm`, widening to `H:MM:SS.mmm` past an hour.
 * Used for the scrubber read-out, so it stays short on narrow screens.
 */
export function formatTimecode(seconds: number): string {
  const safe = isUsableTime(seconds) ? seconds : 0;
  const totalMs = Math.round(safe * 1000);
  const ms = totalMs % 1000;
  const totalSeconds = Math.floor(totalMs / 1000);
  const s = totalSeconds % 60;
  const totalMinutes = Math.floor(totalSeconds / 60);
  const m = totalMinutes % 60;
  const h = Math.floor(totalMinutes / 60);

  const tail = `${pad(s, 2)}.${pad(ms, 3)}`;
  return h > 0 ? `${h}:${pad(m, 2)}:${tail}` : `${m}:${tail}`;
}

/** Format seconds as a compact `M:SS` label for durations and chips. */
export function formatShortDuration(seconds: number): string {
  const safe = isUsableTime(seconds) ? seconds : 0;
  const totalSeconds = Math.round(safe);
  const s = totalSeconds % 60;
  const totalMinutes = Math.floor(totalSeconds / 60);
  const m = totalMinutes % 60;
  const h = Math.floor(totalMinutes / 60);
  return h > 0 ? `${h}:${pad(m, 2)}:${pad(s, 2)}` : `${m}:${pad(s, 2)}`;
}

/** A timecode with no separators, safe to drop into a file name. */
export function timecodeSlug(seconds: number): string {
  const safe = isUsableTime(seconds) ? seconds : 0;
  const totalMs = Math.round(safe * 1000);
  const ms = totalMs % 1000;
  const totalSeconds = Math.floor(totalMs / 1000);
  const s = totalSeconds % 60;
  const m = Math.floor(totalSeconds / 60) % 60;
  const h = Math.floor(totalSeconds / 3600);
  return `${pad(h, 2)}h${pad(m, 2)}m${pad(s, 2)}s${pad(ms, 3)}`;
}

export const MIN_FPS = 1;
export const MAX_FPS = 240;
export const DEFAULT_FPS = 30;

/** Coerce arbitrary user input into a sane frame rate. */
export function normalizeFps(value: unknown, fallback: number = DEFAULT_FPS): number {
  const parsed = typeof value === 'number' ? value : Number.parseFloat(String(value ?? ''));
  if (!Number.isFinite(parsed) || parsed <= 0) return fallback;
  return clamp(parsed, MIN_FPS, MAX_FPS);
}

/**
 * Frame rates video is commonly made at, lowest first. The fractional ones are
 * the NTSC rates, exactly 24000/1001, 30000/1001 and 60000/1001.
 */
export const STANDARD_FPS: readonly number[] = [
  24000 / 1001,
  24,
  25,
  30000 / 1001,
  30,
  50,
  60000 / 1001,
  60,
  120,
  240,
];

/** Rates closer than this are the same rate (29.97 typed vs 30000/1001 read from a file). */
const SAME_RATE = 0.005;

/**
 * The next standard rate above (`direction` > 0) or below `fps`. At either end
 * of the list it stays where it is rather than wrapping round.
 */
export function stepStandardFps(fps: number, direction: number): number {
  const current = normalizeFps(fps);
  if (direction > 0) return STANDARD_FPS.find((rate) => rate > current + SAME_RATE) ?? current;
  return [...STANDARD_FPS].reverse().find((rate) => rate < current - SAME_RATE) ?? current;
}

/**
 * One whole frame per second up or down. From a fractional rate the first step
 * lands on the whole number in that direction — 29.97 goes to 30 or 29 — and
 * whole steps continue from there.
 */
export function stepWholeFps(fps: number, direction: number): number {
  const current = normalizeFps(fps);
  const whole = Math.abs(current - Math.round(current)) < 1e-6;
  const next = whole
    ? Math.round(current) + Math.sign(direction)
    : direction > 0
      ? Math.ceil(current)
      : Math.floor(current);
  return clamp(next, MIN_FPS, MAX_FPS);
}

/** A frame rate for display: up to three decimals, no trailing zeros (23.976, 29.97, 60). */
export function formatFps(fps: number): string {
  return String(Number(normalizeFps(fps).toFixed(3)));
}

/** Seconds occupied by a single frame at `fps`. */
export function frameDuration(fps: number): number {
  return 1 / normalizeFps(fps);
}

/** Zero-based frame index containing `time`. */
export function frameIndexAt(time: number, fps: number): number {
  if (!isUsableTime(time)) return 0;
  return Math.floor(time * normalizeFps(fps) + 1e-6);
}

/** Start time of frame `index`, nudged inside the frame to survive rounding. */
export function timeForFrame(index: number, fps: number): number {
  const safeIndex = Number.isFinite(index) && index > 0 ? Math.floor(index) : 0;
  const step = frameDuration(fps);
  return safeIndex * step + step / 2;
}

/**
 * Where each frame of a clip sits on the video's timeline.
 *
 * Times handed to the video are frame centres, never boundaries: a time on the
 * boundary between two frames is shown as either one depending on rounding,
 * which makes a step repeat one frame and skip the next.
 */
export interface FrameTimeline {
  /** Frames in the clip; at least 1. */
  readonly count: number;
  /**
   * The frame on show at `time`. Before the first frame that is frame 0, which
   * is what a browser shows there; past the last it is the last frame.
   */
  indexAt(time: number): number;
  /** When frame `index` starts showing. */
  startOf(index: number): number;
  /** Half-way through frame `index`: the time to seek to for it. */
  centreOf(index: number): number;
}

/** Times closer than this are the same instant. */
const SAME_INSTANT = 1e-6;

function clampIndex(index: number, count: number): number {
  return clamp(Number.isFinite(index) ? Math.trunc(index) : 0, 0, count - 1);
}

/**
 * Frames every 1/fps seconds from time 0. Right for a constant-rate clip whose
 * video starts with the file, and the only option when the file's own frame
 * times can't be read. A last frame cut short by the clip's end is centred in
 * the part that exists.
 */
export function gridTimeline(fps: number, duration: number): FrameTimeline {
  const rate = normalizeFps(fps);
  const end = isUsableTime(duration) && duration > 0 ? duration : 0;
  const count = Math.max(1, Math.ceil(end * rate - 1e-6));
  const startOf = (index: number): number => clampIndex(index, count) / rate;
  return {
    count,
    indexAt: (time) => clampIndex(frameIndexAt(time, rate), count),
    startOf,
    centreOf: (index) => {
      const i = clampIndex(index, count);
      const start = i / rate;
      const next = (i + 1) / rate;
      return (start + (end > 0 ? Math.min(next, end) : next)) / 2;
    },
  };
}

/**
 * Frames at the times the file records for them, for clips whose frames are
 * not evenly spaced from 0: a variable-rate phone recording, a screen
 * recording that holds a frame while nothing moves, a video track that starts
 * after the audio. `starts` must be ascending and non-empty; `end` is when the
 * last frame stops showing.
 */
export function tableTimeline(starts: ArrayLike<number>, end: number): FrameTimeline {
  const count = starts.length;
  const startOf = (index: number): number => starts[clampIndex(index, count)]!;
  const endOf = (index: number): number => {
    const i = clampIndex(index, count);
    if (i + 1 < count) return starts[i + 1]!;
    return Math.max(end, starts[i]!);
  };
  return {
    count,
    indexAt: (time) => {
      if (!isUsableTime(time)) return 0;
      let lo = 0;
      let hi = count - 1;
      while (lo < hi) {
        const mid = (lo + hi + 1) >> 1;
        if (starts[mid]! <= time + SAME_INSTANT) lo = mid;
        else hi = mid - 1;
      }
      return lo;
    },
    startOf,
    // A first frame that starts before 0 (cut into by the edit list) is shown
    // from 0, so its centre is taken over the part that is on the timeline.
    centreOf: (index) => (Math.max(0, startOf(index)) + endOf(index)) / 2,
  };
}

/**
 * The last frame on show before `time`: the frame containing it, or the one
 * before when `time` is exactly where a frame starts. Used for the end of a
 * range, so an end on a frame boundary doesn't take in the frame after it.
 */
export function indexBefore(timeline: FrameTimeline, time: number): number {
  const index = timeline.indexAt(time);
  if (index > 0 && Math.abs(timeline.startOf(index) - time) <= SAME_INSTANT) return index - 1;
  return index;
}

/** The centre of the frame on show at `time`. */
export function snapToFrame(timeline: FrameTimeline, time: number): number {
  return timeline.centreOf(timeline.indexAt(time));
}

/**
 * Step `offset` whole frames from `time` along `timeline`, landing on the
 * centre of the target frame. From a centre, repeated taps can't drift.
 */
export function stepFrames(timeline: FrameTimeline, time: number, offset: number): number {
  return timeline.centreOf(timeline.indexAt(time) + Math.trunc(offset));
}

/** Step `offset` whole frames from `time` at a constant `fps`, clamped to the clip. */
export function stepByFrames(time: number, offset: number, fps: number, duration: number): number {
  if (!isUsableTime(duration) || duration <= 0) return 0;
  return stepFrames(gridTimeline(fps, duration), time, offset);
}
