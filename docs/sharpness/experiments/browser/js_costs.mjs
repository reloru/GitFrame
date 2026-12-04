/**
 * What would the frame merge (fba.py) and focus peaking (peaking.py) cost in
 * plain JavaScript?
 *
 *   node docs/sharpness/experiments/browser/js_costs.mjs
 *
 * Times an in-place radix-2 2D FFT of a 128x128 tile, the unit of work the
 * merge repeats, and multiplies out a 1080p and a 4K merge of 5 frames; then
 * the peaking mask on a 512x288 luma image. V8 on a container CPU, not a
 * phone: read it as an order of magnitude.
 */

const N = 128;

function fft1d(re, im, n, offset, stride) {
  for (let i = 1, j = 0; i < n; i += 1) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) {
      const a = offset + i * stride;
      const b = offset + j * stride;
      let t = re[a];
      re[a] = re[b];
      re[b] = t;
      t = im[a];
      im[a] = im[b];
      im[b] = t;
    }
  }
  for (let len = 2; len <= n; len <<= 1) {
    const ang = (-2 * Math.PI) / len;
    const wr = Math.cos(ang);
    const wi = Math.sin(ang);
    for (let i = 0; i < n; i += len) {
      let cr = 1;
      let ci = 0;
      for (let k = 0; k < len / 2; k += 1) {
        const a = offset + (i + k) * stride;
        const b = offset + (i + k + len / 2) * stride;
        const xr = re[b] * cr - im[b] * ci;
        const xi = re[b] * ci + im[b] * cr;
        re[b] = re[a] - xr;
        im[b] = im[a] - xi;
        re[a] += xr;
        im[a] += xi;
        const ncr = cr * wr - ci * wi;
        ci = cr * wi + ci * wr;
        cr = ncr;
      }
    }
  }
}

function fft2d(re, im) {
  for (let r = 0; r < N; r += 1) fft1d(re, im, N, r * N, 1);
  for (let c = 0; c < N; c += 1) fft1d(re, im, N, c, N);
}

const re = new Float64Array(N * N);
const im = new Float64Array(N * N);
for (let i = 0; i < re.length; i += 1) re[i] = Math.sin(i * 0.37) * 100;
for (let i = 0; i < 200; i += 1) fft2d(re, im);
const runs = 2000;
const t0 = performance.now();
for (let i = 0; i < runs; i += 1) fft2d(re, im);
const per = (performance.now() - t0) / runs;

// Per tile, as fba.py does it but with the spectrum of each neighbour reused for its
// alignment: reference forward + inverse, and per neighbour one forward (spectrum and
// correlation) and one inverse (correlation peak). Tiles of 128 px every 64 px.
const tiles = (w, h) => Math.ceil((w - 64) / 64) * Math.ceil((h - 64) / 64);
const perTile = (neighbours) => 2 + neighbours * 2;
for (const [name, w, h] of [['1080p', 1920, 1080], ['4K', 3840, 2160]]) {
  const count = tiles(w, h) * perTile(4);
  console.log(`${name}: ${tiles(w, h)} tiles, ${count} FFTs, about ${((count * per) / 1000).toFixed(1)} s for 5 frames`);
}
console.log(`one 128x128 complex 2D FFT: ${per.toFixed(3)} ms`);

// Focus peaking: Sobel slope over the 9x9 local range, as peaking.py.
function crispMask(y, w, h, out) {
  const lo = new Float32Array(w * h);
  const hi = new Float32Array(w * h);
  const tmpLo = new Float32Array(w * h);
  const tmpHi = new Float32Array(w * h);
  // Separable 9-wide min/max, edges clamped.
  for (let r = 0; r < h; r += 1) {
    for (let c = 0; c < w; c += 1) {
      let mn = Infinity;
      let mx = -Infinity;
      for (let k = -4; k <= 4; k += 1) {
        const v = y[r * w + Math.min(w - 1, Math.max(0, c + k))];
        if (v < mn) mn = v;
        if (v > mx) mx = v;
      }
      tmpLo[r * w + c] = mn;
      tmpHi[r * w + c] = mx;
    }
  }
  for (let r = 0; r < h; r += 1) {
    for (let c = 0; c < w; c += 1) {
      let mn = Infinity;
      let mx = -Infinity;
      for (let k = -4; k <= 4; k += 1) {
        const i = Math.min(h - 1, Math.max(0, r + k)) * w + c;
        if (tmpLo[i] < mn) mn = tmpLo[i];
        if (tmpHi[i] > mx) mx = tmpHi[i];
      }
      lo[r * w + c] = mn;
      hi[r * w + c] = mx;
    }
  }
  let count = 0;
  for (let r = 1; r < h - 1; r += 1) {
    for (let c = 1; c < w - 1; c += 1) {
      const i = r * w + c;
      const gx = (y[i - w + 1] + 2 * y[i + 1] + y[i + w + 1] - y[i - w - 1] - 2 * y[i - 1] - y[i + w - 1]) / 8;
      const gy = (y[i + w - 1] + 2 * y[i + w] + y[i + w + 1] - y[i - w - 1] - 2 * y[i - w] - y[i - w + 1]) / 8;
      const range = hi[i] - lo[i];
      const crisp = range >= 24 && Math.hypot(gx, gy) >= 0.25 * range;
      out[i] = crisp ? 1 : 0;
      count += crisp ? 1 : 0;
    }
  }
  return count;
}

const PW = 512;
const PH = 288;
const luma = new Float32Array(PW * PH);
for (let i = 0; i < luma.length; i += 1) luma[i] = 128 + 100 * Math.sin(i * 0.13) * Math.cos(i * 0.007);
const mask = new Uint8Array(PW * PH);
for (let i = 0; i < 20; i += 1) crispMask(luma, PW, PH, mask);
const peakRuns = 200;
const p0 = performance.now();
for (let i = 0; i < peakRuns; i += 1) crispMask(luma, PW, PH, mask);
console.log(`focus peaking mask at ${PW}x${PH}: ${((performance.now() - p0) / peakRuns).toFixed(2)} ms`);
