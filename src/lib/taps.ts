/**
 * Telling a double tap from two separate taps, for the guard in ui.ts that
 * stops a double tap zooming the page.
 */

/** A second tap starting this soon after the first ended can make a double tap. */
export const DOUBLE_TAP_MS = 350;
/** ...if it lands this close to the first. */
export const DOUBLE_TAP_REACH_PX = 45;
/** A touch that moves further than this is a drag, not a tap. */
export const TAP_SLOP_PX = 10;

interface Point {
  readonly x: number;
  readonly y: number;
}

/**
 * Follows one finger's touches. `start` and `end` are fed every touchstart and
 * touchend; `end` says whether that touch was the second tap of a double tap.
 */
export class TapTracker {
  private down: (Point & { readonly at: number }) | null = null;
  private lastTap: (Point & { readonly at: number }) | null = null;

  /** A finger went down; `fingers` is how many are down now. */
  start(fingers: number, point: Point | undefined, at: number): void {
    this.down = fingers === 1 && point ? { ...point, at } : null;
    if (fingers !== 1) this.lastTap = null;
  }

  /**
   * A finger lifted; `fingers` is how many are still down. True when this was
   * a tap that began close enough, in time and place, to the tap before it.
   */
  end(fingers: number, point: Point | undefined, at: number): boolean {
    const down = this.down;
    this.down = null;
    if (!down || fingers !== 0 || !point || distance(down, point) > TAP_SLOP_PX) {
      this.lastTap = null;
      return false;
    }
    const last = this.lastTap;
    const double =
      last !== null && down.at - last.at <= DOUBLE_TAP_MS && distance(last, down) <= DOUBLE_TAP_REACH_PX;
    // A third tap pairs with the second, so a run of quick taps is guarded throughout.
    this.lastTap = { ...point, at };
    return double;
  }
}

function distance(a: Point, b: Point): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}
