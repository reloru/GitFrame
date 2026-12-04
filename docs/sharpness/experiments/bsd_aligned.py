"""Judge the frames of a window on the same piece of scene.

    python3 -I bsd_aligned.py DATA_DIR > results/bsd_aligned.md

A whole-frame score compares different content whenever the camera moves:
in a pan, one frame is mostly flat wall and the next mostly foliage. Here
every frame in a +/-k window is aligned to the middle frame (translation by
phase correlation on a small copy), the region all of them show is cut out
of each, and only that region is scored. Content is then the same for every
frame, so what differs is blur.
"""
import glob
import os
import sys

import numpy as np

import metrics as m

EDGE = 320  # analysis size; bsd_analyse.py shows 320 loses nothing against 640 here
K = 7


def shift(a, b):
    """(dy, dx) that moves b onto a, by phase correlation, to the pixel."""
    fa = np.fft.rfft2(a - a.mean())
    fb = np.fft.rfft2(b - b.mean())
    r = fa * np.conj(fb)
    r /= np.maximum(np.abs(r), 1e-9)
    c = np.fft.irfft2(r, s=a.shape)
    dy, dx = np.unravel_index(np.argmax(c), c.shape)
    h, w = a.shape
    return (dy - h if dy > h // 2 else dy), (dx - w if dx > w // 2 else dx)


def common_box(shifts, h, w):
    """Box in the middle frame's coordinates that every shifted frame covers."""
    top = max(0, *(dy for dy, _ in shifts))
    left = max(0, *(dx for _, dx in shifts))
    bottom = min(h, *(h + dy for dy, _ in shifts))
    right = min(w, *(w + dx for _, dx in shifts))
    return top, left, bottom, right


def main(data):
    total_hit = {'whole': [], 'common': []}
    shortfall = {'whole': [], 'common': [], 'random': []}
    coverage = []
    for seq_dir in sorted(glob.glob(os.path.join(data, 'BSD_2ms16ms/test/*'))):
        blur_paths = sorted(glob.glob(os.path.join(seq_dir, 'Blur/RGB/*.png')))
        frames, gts = [], []
        for p in blur_paths:
            y = m.load_luma(p)
            ref = m.match_photometry(y, m.load_luma(p.replace('/Blur/', '/Sharp/')))
            gts.append(m.ssim(y, ref))
            frames.append(m.downscale(y, EDGE))
        gts = np.array(gts)
        small = [m.downscale(f, 128) for f in frames]
        scale = frames[0].shape[1] / small[0].shape[1]
        whole = np.array([m.crete(f) for f in frames])
        h, w = frames[0].shape
        for c in range(K, len(frames) - K):
            idx = range(c - K, c + K + 1)
            shifts = []
            for i in idx:
                dy, dx = shift(small[c], small[i])
                shifts.append((int(round(dy * scale)), int(round(dx * scale))))
            top, left, bottom, right = common_box(shifts, h, w)
            g = gts[c - K:c + K + 1]
            best = g.max()
            shortfall['random'].append(best - g.mean())
            pick_w = int(np.argmax(whole[c - K:c + K + 1]))
            shortfall['whole'].append(best - g[pick_w])
            total_hit['whole'].append(best - g[pick_w] <= 0.01)
            if bottom - top < 48 or right - left < 48:
                # Too little shared scene: fall back to whole frames.
                pick_c = pick_w
                coverage.append(0.0)
            else:
                coverage.append((bottom - top) * (right - left) / (h * w))
                scores = []
                for (dy, dx), i in zip(shifts, idx):
                    # Frame i's pixel (y - dy, x - dx) shows the middle frame's (y, x).
                    crop = frames[i][top - dy:bottom - dy, left - dx:right - dx]
                    scores.append(m.crete(crop) if crop.size else None)
                scores = np.array([s if s is not None else -1 for s in scores])
                pick_c = int(np.argmax(scores))
            shortfall['common'].append(best - g[pick_c])
            total_hit['common'].append(best - g[pick_c] <= 0.01)
        print(f'<!-- {os.path.basename(seq_dir)} done -->', flush=True)

    rand = np.mean(shortfall['random'])
    print('# Scoring only the scene every frame in the window shares\n')
    print(f'BSD 2ms/16ms test split, +/-{K} frame windows, scored at {EDGE} px. Produced by `bsd_aligned.py`.\n')
    print('| method | random pick\'s shortfall removed | pick within 0.01 SSIM of best |')
    print('|---|---|---|')
    for name, label in (('whole', 'whole frame (today)'), ('common', 'shared region only')):
        print(f'| {label} | {1 - np.mean(shortfall[name]) / rand:.0%} | {np.mean(total_hit[name]):.0%} |')
    print(f'\nShared region: median {np.median(coverage):.0%} of the frame; '
          f'{np.mean(np.array(coverage) == 0):.0%} of windows had too little and fell back to whole frames.')


if __name__ == '__main__':
    main(sys.argv[1])
