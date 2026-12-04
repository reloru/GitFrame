/**
 * Drive bench.ts in headless Chromium and print a table.
 *
 *   node docs/sharpness/experiments/browser/run_bench.mjs CLIPS_DIR [clip ...]
 *
 * Bundles bench.ts with the repo's esbuild, serves it and the clips from a
 * throwaway local server, and runs each mode at each analysis size. Uses the
 * Chromium that ships with Playwright.
 */
import { Buffer } from 'node:buffer';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import * as esbuild from 'esbuild';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const here = dirname(fileURLToPath(import.meta.url));
const clipsDir = resolve(process.argv[2]);
const clips = process.argv.slice(3);

const bundle = await esbuild.build({
  entryPoints: [join(here, 'bench.ts')],
  bundle: true,
  format: 'esm',
  write: false,
  target: 'es2022',
});
const js = bundle.outputFiles[0].text;
const html = '<!doctype html><meta charset="utf-8"><body><script type="module" src="/bench.js"></script>';

// Everything served is loaded before the server starts, so a request can
// only ever name one of these entries, never a path on disk.
const files = new Map([
  ['/', { type: 'text/html', data: Buffer.from(html) }],
  ['/bench.js', { type: 'text/javascript', data: Buffer.from(js) }],
]);
for (const clip of clips) files.set(`/${clip}`, { type: 'video/mp4', data: await readFile(join(clipsDir, clip)) });

const server = createServer((req, res) => {
  const entry = files.get(new URL(req.url, 'http://x').pathname);
  if (!entry) {
    res.statusCode = 404;
    return res.end();
  }
  const { type, data } = entry;
  res.setHeader('Content-Type', type);
  res.setHeader('Accept-Ranges', 'bytes');
  const range = req.headers.range?.match(/bytes=(\d+)-(\d*)/);
  if (range) {
    const start = Number(range[1]);
    const end = range[2] ? Number(range[2]) : data.length - 1;
    res.statusCode = 206;
    res.setHeader('Content-Range', `bytes ${start}-${end}/${data.length}`);
    return res.end(data.subarray(start, end + 1));
  }
  return res.end(data);
});
await new Promise((r) => server.listen(0, r));
const base = `http://127.0.0.1:${server.address().port}`;

const browser = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
const page = await browser.newPage();
await page.goto(base);
await page.waitForFunction(() => typeof window.runBench === 'function');
console.log(JSON.stringify(await page.evaluate(() => window.probe())));

const specs = [];
for (const clip of clips) {
  for (const edge of [0, 1024, 512, 320, 256]) specs.push({ mode: 'seek', url: `/${clip}`, edge, frames: 60 });
  for (const edge of [0, 256]) for (const rate of [1, 2, 4]) specs.push({ mode: 'play', url: `/${clip}`, edge, rate });
  for (const edge of [0, 1024, 512, 320, 256]) specs.push({ mode: 'webcodecs', url: `/${clip}`, edge, frames: 300 });
}

console.log('| clip | mode | edge | frames | ms/frame | draw+read ms | score ms | note |');
console.log('|---|---|---|---|---|---|---|---|');
for (const spec of specs) {
  try {
    const r = await page.evaluate((s) => window.runBench(s), spec);
    console.log(`| ${spec.url.slice(1)} | ${r.mode} | ${r.edge || 'none'} | ${r.frames} | ${r.perFrameMs} | ${r.drawMs} | ${r.scoreMs} | ${r.note ?? ''} |`);
  } catch (error) {
    console.log(`| ${spec.url.slice(1)} | ${spec.mode} | ${spec.edge} | - | - | - | - | ${String(error).slice(0, 80)} |`);
  }
}
await browser.close();
server.close();
