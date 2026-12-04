/**
 * Check that metrics.py's `crete` is the app's metric, on real frames.
 *
 *   python3 -I docs/sharpness/experiments/dump_frames.py DATA_DIR OUT_DIR
 *   node --experimental-strip-types docs/sharpness/experiments/check_against_app.mjs OUT_DIR
 *
 * dump_frames.py writes raw RGBA frames and the Python scores; this scores the
 * same pixels with src/lib/sharpness.ts and prints the largest difference.
 */
import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { blurEffect } from '../../../src/lib/sharpness.ts';

const dir = process.argv[2];
const index = JSON.parse(await readFile(join(dir, 'index.json'), 'utf8'));
let worst = 0;
for (const item of index) {
  const data = new Uint8ClampedArray(await readFile(join(dir, item.file)));
  const app = blurEffect({ data, width: item.width, height: item.height });
  const diff = Math.abs(app - item.python);
  worst = Math.max(worst, diff);
  console.log(`${item.file}: app ${app.toFixed(9)} python ${item.python.toFixed(9)}`);
}
console.log(`${index.length} frames, largest difference ${worst.toExponential(2)}`);
