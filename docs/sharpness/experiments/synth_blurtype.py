"""Can the score say *why* a frame is soft: shake (directional) or focus (all directions)?

    python3 -I synth_blurtype.py DATA_DIR > results/blur_type.md

The reason matters for what to do next: shake changes from frame to frame,
so a sharper frame is probably nearby; missed focus lasts, so the
neighbours are probably just as soft. Motion blur smears along one direction
and leaves detail across it; defocus smears every direction equally. The
Crété blur measured along several directions should show the difference.

Sharp BSD frames (320 px) are blurred synthetically, with severities chosen
so both kinds lower the whole-frame score by similar amounts. Half the
frames set the threshold; the other half test it. Then the same feature is
read on BSD's real blurred frames, which are camera shake.
"""
import glob
import os
import sys

import numpy as np
from scipy import ndimage

import metrics as m
from synth_subject import line_kernel

RNG = np.random.default_rng(11)


def disk(r):
    n = int(np.ceil(r)) * 2 + 1
    yy, xx = np.mgrid[:n, :n] - n // 2
    k = (xx * xx + yy * yy <= r * r).astype(float)
    return k / k.sum()


def directional_blur(y, angles=8):
    """Crété blur along `angles` directions, by rotating the frame and measuring along rows."""
    s = ndimage.median_filter(y, size=3, mode='nearest')
    out = []
    for i in range(angles):
        a = 180 * i / angles
        r = ndimage.rotate(s, a, reshape=False, order=1, mode='reflect')
        h, w = r.shape
        r = r[h // 5:-h // 5, w // 5:-w // 5]
        sf, sv = m._axis_sums(r, 1)
        out.append((sf - sv) / sf)
    return np.array(out)


def anisotropy(b):
    return float((b.max() - b.min()) / b.mean())


def main(data):
    paths = sorted(glob.glob(os.path.join(data, 'BSD_2ms16ms/test/*/Sharp/RGB/*.png')))[::6]
    feats, labels, drops = [], [], []
    for p in paths:
        y = m.downscale(m.load_luma(p), 320)
        base = m.crete(y)
        if RNG.random() < 0.5:
            k = line_kernel(RNG.uniform(4, 12), RNG.uniform(0, np.pi))
            label = 1
        else:
            k = disk(RNG.uniform(1.5, 3.5))
            label = 0
        b = ndimage.convolve(y, k, mode='nearest') + RNG.normal(0, 1.5, y.shape)
        b = b.astype(np.float32)
        feats.append(anisotropy(directional_blur(b)))
        labels.append(label)
        drops.append(base - m.crete(b))
    feats, labels, drops = np.array(feats), np.array(labels), np.array(drops)
    idx = RNG.permutation(len(feats))
    train, test = idx[: len(idx) // 2], idx[len(idx) // 2:]
    ts = np.unique(feats[train])
    best_t = max(ts, key=lambda t: np.mean((feats[train] > t) == labels[train]))
    acc = np.mean((feats[test] > best_t) == labels[test])
    print('# Shake or focus?\n')
    print(f'{len(feats)} sharp BSD frames at 320 px, half given motion blur (4-12 px, any angle), half defocus')
    print('(disk, radius 1.5-3.5 px). Feature: spread of the Crété blur measured along 8 directions, (max - min) / mean.')
    print('Produced by `synth_blurtype.py`.\n')
    print(f'- Whole-frame score drop: motion {drops[labels == 1].mean():.1f} points, defocus {drops[labels == 0].mean():.1f} points on average.')
    print(f'- Directional spread: motion median {np.median(feats[labels == 1]):.2f}, defocus median {np.median(feats[labels == 0]):.2f}.')
    print(f'- One threshold ({best_t:.2f}, set on half the frames) labels the other half correctly **{acc:.0%}** of the time.\n')

    real = []
    for seq_dir in sorted(glob.glob(os.path.join(data, 'BSD_2ms16ms/test/*'))):
        for p in sorted(glob.glob(os.path.join(seq_dir, 'Blur/RGB/*.png')))[::15]:
            y = m.load_luma(p)
            gt = m.ssim(y, m.match_photometry(y, m.load_luma(p.replace('/Blur/', '/Sharp/'))))
            real.append((gt, anisotropy(directional_blur(m.downscale(y, 320)))))
    real = np.array(real)
    soft = real[real[:, 0] < 0.85, 1]
    crisp = real[real[:, 0] > 0.95, 1]
    print('Real BSD frames (camera shake):\n')
    print(f'- clearly blurred (SSIM < 0.85, {len(soft)} frames): median spread {np.median(soft):.2f}, '
          f'{np.mean(soft > best_t):.0%} labelled shake;')
    print(f'- near-sharp (SSIM > 0.95, {len(crisp)} frames): median spread {np.median(crisp):.2f}.')


if __name__ == '__main__':
    main(sys.argv[1])
