/**
 * How much of a batch run is the capture-time sharpness score?
 *
 *   node docs/sharpness/experiments/browser/batch_cost.mjs CLIP RUNS
 *
 * Builds the app twice into a scratch directory, once as it is and once with
 * the score taken out of `capture()` (the analysis canvas isn't drawn and no
 * score is computed), then drives each build in headless Chromium at phone
 * size: load CLIP, Every frame, Extract, read "ms per frame" from the
 * last-run line. Runs alternate between the builds, as PR #39's timing did.
 */
import { cp, mkdtemp, readdir, readFile, rm, symlink, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, extname, join, relative, resolve, sep } from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const repo = resolve(dirname(fileURLToPath(import.meta.url)), '../../../..');
const clip = resolve(process.argv[2]);
const runs = Number(process.argv[3] ?? 3);

async function buildVariant(name, patch) {
  const dir = await mkdtemp(join(tmpdir(), `gitframe-${name}-`));
  for (const part of ['src', 'scripts', 'package.json']) await cp(join(repo, part), join(dir, part), { recursive: true });
  await symlink(join(repo, 'node_modules'), join(dir, 'node_modules'));
  if (patch) {
    const file = join(dir, 'src/app/extractor.ts');
    const before = await readFile(file, 'utf8');
    const after = patch(before);
    if (after === before) throw new Error('patch did not apply');
    await writeFile(file, after);
  }
  execFileSync('node', ['scripts/build.mjs'], { cwd: dir, stdio: 'ignore' });
  return { dir, client: join(dir, 'dist/client') };
}

const noScore = (src) =>
  src
    .replace('scoring = drawForSharpness(video, sourceSize);', 'scoring = null;')
    .replace(
      'if (scoring) sharpness = sharpnessScore(scoring.ctx.getImageData(0, 0, scoring.size.width, scoring.size.height));',
      'void scoring;',
    );

const builds = { today: await buildVariant('today'), 'no score': await buildVariant('noscore', noScore) };

// The built client is loaded before the server starts, so a request can only
// ever name one of these entries, never a path on disk.
async function serve(root) {
  const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml' };
  const files = new Map();
  for (const entry of await readdir(root, { recursive: true, withFileTypes: true })) {
    if (!entry.isFile()) continue;
    const full = join(entry.parentPath, entry.name);
    const path = `/${relative(root, full).split(sep).join('/')}`;
    files.set(path, { type: types[extname(full)] ?? 'application/octet-stream', data: await readFile(full) });
  }
  files.set('/', files.get('/index.html'));
  const server = createServer((req, res) => {
    const entry = files.get(new URL(req.url, 'http://x').pathname);
    if (!entry) {
      res.statusCode = 404;
      return res.end();
    }
    res.setHeader('Content-Type', entry.type);
    return res.end(entry.data);
  });
  return new Promise((r) => server.listen(0, () => r(server)));
}

const browser = await chromium.launch();
const results = Object.fromEntries(Object.keys(builds).map((k) => [k, []]));
for (let i = 0; i < runs; i += 1) {
  for (const [name, build] of Object.entries(builds)) {
    const server = await serve(build.client);
    const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
    await page.goto(`http://127.0.0.1:${server.address().port}/`);
    await page.setInputFiles('#file-input', clip);
    await page.waitForSelector('#workspace:not([hidden])');
    await page.waitForFunction(() => document.querySelector('#video').readyState >= 2);
    await page.click('#auto-panel summary');
    await page.click('#mode-every');
    await page.click('#auto-btn');
    await page.waitForSelector('#last-run:not([hidden])', { timeout: 600000 });
    const text = await page.textContent('#last-run');
    const ms = Number(text.match(/(\d+)\s*ms per frame/)[1]);
    results[name].push(ms);
    console.log(`${name}: ${text}`);
    await page.close();
    server.close();
  }
}
await browser.close();
for (const [name, list] of Object.entries(results)) {
  console.log(`${name}: ${list.join(', ')} ms per frame (mean ${Math.round(list.reduce((a, b) => a + b, 0) / list.length)})`);
}
for (const build of Object.values(builds)) await rm(build.dir, { recursive: true, force: true });
