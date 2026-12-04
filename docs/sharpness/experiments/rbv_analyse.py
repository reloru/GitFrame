"""Real hand-held clips: how much does sharpness swing from frame to frame?

    python3 -I rbv_analyse.py DATA_DIR OUT_DIR > results/handheld.md

Run only after bsd_analyse.py showed the metric picks the sharp frame in a
window 77% of the time; here it is trusted to measure. The clips are
1280x720, closer to a phone's resolution than BSD, so this also checks that a
small analysis size picks the same frame as a large one on real footage.
Writes a strip chart per clip and a before/after sheet to OUT_DIR.
"""
import glob
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

import metrics as m

K = 7
SIZES = [1024, 512, 320, 256, 160]


def strip(scores, path, width=600, height=60):
    """A sparkline of one clip's scores: what a sharpness lane under the scrubber would draw."""
    img = Image.new('RGB', (width, height), (11, 15, 20))
    d = ImageDraw.Draw(img)
    lo, hi = np.nanmin(scores), np.nanmax(scores)
    n = len(scores)
    bar = width / n
    for i, s in enumerate(scores):
        t = (s - lo) / max(hi - lo, 1e-9)
        h = 4 + t * (height - 8)
        colour = (int(80 + 150 * (1 - t)), int(90 + 140 * t), 90)
        d.rectangle([i * bar, height - h, (i + 1) * bar - 1, height], fill=colour)
    img.save(path)


def main(data, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    clips = sorted(glob.glob(os.path.join(data, 'Real-Blurred-Videos/blur_video_*')))
    rows = []
    agree = {s: [] for s in SIZES[1:]}
    agree_close = {s: [] for s in SIZES[1:]}
    removed = {s: ([], []) for s in SIZES[1:]}
    shortlist = {s: ([], [], []) for s in SIZES[1:]}
    middle_best = []
    gains = []
    examples = []
    for clip in clips:
        paths = sorted(glob.glob(os.path.join(clip, '*.png')))
        lumas = [m.load_luma(p) for p in paths]
        scores = {s: np.array([m.crete(m.downscale(y, s)) for y in lumas]) for s in SIZES}
        ref = scores[1024]
        spread = np.percentile(ref, 90) - np.percentile(ref, 10)
        steps = np.abs(np.diff(ref))
        rows.append((os.path.basename(clip), ref.min(), ref.max(), np.median(steps), spread))
        strip(ref, os.path.join(out_dir, f'lane_{os.path.basename(clip)}.png'))
        for c in range(K, len(ref) - K):
            w = slice(c - K, c + K + 1)
            best = int(np.argmax(ref[w]))
            middle_best.append(best == K)
            gains.append(ref[w][best] - ref[c])
            for s in SIZES[1:]:
                pick = int(np.argmax(scores[s][w]))
                agree[s].append(pick == best)
                agree_close[s].append(ref[w][best] - ref[w][pick] <= 1.0)
                removed[s][0].append(ref[w][best] - ref[w][pick])
                removed[s][1].append(ref[w][best] - ref[w].mean())
                cand = np.argsort(-scores[s][w])[:3]
                final = cand[int(np.argmax(ref[w][cand]))]
                shortlist[s][0].append(ref[w][best] - ref[w][final])
                shortlist[s][1].append(ref[w][best] - ref[w].mean())
                shortlist[s][2].append(best in cand)
        # Example: within +/-3 frames, where the picture barely changes (thumbnails correlate),
        # the frame that gains most over the middle one.
        thumbs = [m.downscale(y, 64) for y in lumas]
        for c in range(3, len(ref) - 3):
            for b in range(c - 3, c + 4):
                if b == c:
                    continue
                corr = np.corrcoef(thumbs[c].ravel(), thumbs[b].ravel())[0, 1]
                if corr > 0.9:
                    examples.append((os.path.basename(clip), paths[c], paths[b], ref[c], ref[b], c, b))

    print('# Real hand-held clips\n')
    print('Real-Blurred-Videos (MIT), ten 1280x720 clips of 100 frames. Crété score; the "1024" column is')
    print('what the app measures today. Produced by `rbv_analyse.py`.\n')
    print('| clip | score range | median change frame to frame | spread (10th-90th percentile) |')
    print('|---|---|---|---|')
    for name, lo, hi, step, spread in rows:
        print(f'| {name} | {lo:.0f}-{hi:.0f} | {step:.1f} | {spread:.1f} |')
    print('\nMost of these clips are whip pans whose blur grows as they go, so the score trends rather than')
    print('swings, and the picture changes within half a second. That makes them a poor test of "is there a')
    print('sharper frame nearby" (in a steady ramp the sharpest frame of any window sits at its edge); BSD')
    print('answers that. They are used here for resolution and for real hand-held compression and blur.\n')
    print('## Does a small analysis size pick the same frame?\n')
    print('Against the pick at 1024 px, in the same +/-7 windows. "Shortfall removed" treats the 1024 score as')
    print('the truth and asks how much of a random pick\'s shortfall the smaller size removes. Exact agreement')
    print('understates small sizes: on BSD, 320 px and 640 px pick the same frame only 51% of the time while')
    print('landing equally close to the truly sharpest frame, because neighbouring frames are often equally sharp.\n')
    print('| analysis size | same frame | within 1 point of the 1024 pick | shortfall removed (1024 as truth) |')
    print('|---|---|---|---|')
    for s in SIZES[1:]:
        r = 1 - np.mean(removed[s][0]) / np.mean(removed[s][1])
        print(f'| {s} | {np.mean(agree[s]):.0%} | {np.mean(agree_close[s]):.0%} | {r:.0%} |')

    print('\n## Shortlist small, confirm at 1024\n')
    print('Keep the best 3 of the 15 frames by the small score, then choose among them at 1024 px.\n')
    print('| shortlist at | the 1024 pick is on the shortlist | shortfall removed (1024 as truth) |')
    print('|---|---|---|')
    for s in SIZES[1:]:
        r = 1 - np.mean(shortlist[s][0]) / np.mean(shortlist[s][1])
        print(f'| {s} | {np.mean(shortlist[s][2]):.0%} | {r:.0%} |')

    # Before/after sheet for the two clips with the biggest gain.
    examples.sort(key=lambda e: e[4] - e[3], reverse=True)
    chosen, used = [], set()
    for e in examples:
        if e[0] not in used:
            chosen.append(e)
            used.add(e[0])
        if len(chosen) == 3:
            break
    tiles = []
    for name, mid, best, sm, sb, c, b in chosen:
        for path, label in ((mid, f'{name} frame {c + 1}: {sm:.0f}'), (best, f'frame {b + 1}, {abs(b - c)} away: {sb:.0f}')):
            im = Image.open(path).convert('RGB')
            w, h = im.size
            crop = im.crop((w // 2 - 200, h // 2 - 150, w // 2 + 200, h // 2 + 150))
            d = ImageDraw.Draw(crop)
            d.rectangle([0, 0, 400, 18], fill=(0, 0, 0))
            d.text((6, 3), label, fill=(255, 230, 120))
            tiles.append(crop)
    sheet = Image.new('RGB', (800, 300 * (len(tiles) // 2)), (0, 0, 0))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 2) * 400, (i // 2) * 300))
    sheet.save(os.path.join(out_dir, 'handheld_nearby.jpg'), quality=82)
    lanes = Image.new('RGB', (600, 3 * 80), (11, 15, 20))
    d = ImageDraw.Draw(lanes)
    for i, name in enumerate(('blur_video_001', 'blur_video_006', 'blur_video_008')):
        lanes.paste(Image.open(os.path.join(out_dir, f'lane_{name}.png')), (0, i * 80 + 18))
        label = name.replace('blur_video_', 'clip ')
        d.text((4, i * 80 + 3), f'{label}: sharpness of each of its 100 frames, relative to the clip', fill=(200, 200, 200))
    lanes.save(os.path.join(out_dir, 'lanes.png'))
    credit = 'Real-Blurred-Videos (Hugging Face dataset FrankZhou01/Real-Blurred-Videos), MIT licence.'
    print('\n![Three clips as a sharpness lane would draw them](lanes.png)')
    print(f'\nScores of frames from {credit}')
    print('\n![A frame (left) and a frame at most 3 away showing nearly the same picture (right), centre crops at full size](handheld_nearby.jpg)')
    print(f'\nFrames from {credit}')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
