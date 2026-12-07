"""Second round: candidates designed after section 22's first results.

    python3 clip_round2.py WORK_DIR [CANDIDATE...]

Tuned only on what section 22 allows: the shake set, and the compression
test from clip_phase.py (same pictures, P-frame against B-frame, and 1 px of
blur against none). The subject set, the labels and BSD stay held out and
are run by clip_eval.py once a candidate is chosen.

Prints, per candidate: shake pairs at a 1 px gap and the ±3 window; in the
compression test, how often the P-frame copy outscores the B-frame copy and
how big that effect is against the 1 px blur effect on the same frames.
"""
import os
import sys
from multiprocessing import Pool

import numpy as np
from scipy import ndimage

import metrics as m
from clip_eval import CANDIDATES as ROUND1, pairs_by_gap, window

BLOCK = 16


def grad_energy(y, sigma):
    """Squared gradient of the luma smoothed by a Gaussian of `sigma` px (0: plain Sobel)."""
    s = ndimage.gaussian_filter(y.astype(np.float64), sigma) if sigma > 0 else y.astype(np.float64)
    gx = ndimage.sobel(s, 1, mode='nearest') / 8
    gy = ndimage.sobel(s, 0, mode='nearest') / 8
    return gx * gx + gy * gy


def log_energy(y, sigma):
    """Squared Laplacian of Gaussian at `sigma` px, scale-normalised."""
    return (sigma * sigma * ndimage.gaussian_laplace(y.astype(np.float64), sigma)) ** 2


def block_means(e, block=BLOCK):
    h, w = e.shape
    h2, w2 = h - h % block, w - w % block
    return e[:h2, :w2].reshape(h2 // block, block, w2 // block, block).mean(axis=(1, 3))


def geo_pool(e, floor):
    """Mean log of block energies: every region counts the same, however much contrast it has."""
    return float(np.mean(np.log(block_means(e) + floor)))


def round2():
    c = {}
    for s in (0, 0.5, 1.0, 1.5):
        c[f'gradient energy, smoothed {s}'] = lambda y, s=s: float(np.log(grad_energy(y, s).mean()))
        c[f'gradient energy, smoothed {s}, region mean of log'] = lambda y, s=s: geo_pool(grad_energy(y, s), 1.0)
    for s in (0.7, 1.0, 1.5, 2.0):
        c[f'LoG energy {s}'] = lambda y, s=s: float(np.log(log_energy(y, s).mean()))
        c[f'LoG energy {s}, region mean of log'] = lambda y, s=s: geo_pool(log_energy(y, s), 1.0)
    c['band ratio LoG 1.0 / 2.0'] = lambda y: float(log_energy(y, 1.0).mean() / log_energy(y, 2.0).mean())
    return c


CANDIDATES = {**ROUND1, **round2()}


def score_frame(args):
    rgb, names = args
    y = m.downscale(m.luma(rgb), 1024)
    return [CANDIDATES[n](y) for n in names]


def score_all(frames, names):
    with Pool(4) as pool:
        rows = pool.map(score_frame, [(f, names) for f in frames], chunksize=8)
    return np.array(rows, dtype=np.float64)


def main(work, *only):
    names = [n for n in CANDIDATES if not only or any(o in n for o in only)]
    shake = np.load(os.path.join(work, 'shake.npz'))
    phase = np.load(os.path.join(work, 'phase.npz'))
    s_shake = score_all(shake['frames'], names)
    s_a = score_all(phase['a'], names)
    s_b = score_all(phase['b'], names)
    s_c = score_all(phase['c'], names)
    ta, tb = phase['a_types'], phase['b_types']
    swap = np.flatnonzero(((ta == 'P') & (tb == 'B')) | ((ta == 'B') & (tb == 'P')))
    print('| measure | shake, 1 px gap | shake ±3 window | P copy above B copy | P/B effect ÷ 1 px blur effect |')
    print('|---|---|---|---|---|')
    for k, name in enumerate(names):
        g = pairs_by_gap(s_shake[:, k], shake['levels'])
        w, _ = window(s_shake[:, k], shake['levels'])
        p = np.where(ta[swap] == 'P', s_a[swap, k], s_b[swap, k])
        b = np.where(ta[swap] == 'P', s_b[swap, k], s_a[swap, k])
        p_above = float(np.mean(np.where(p > b, 1, np.where(p == b, 0.5, 0))))
        blur_effect = np.median(s_a[:, k] - s_c[:, k])
        ratio = np.median(np.abs(p - b)) / abs(blur_effect)
        print(f'| {name} | {g[1]:.0%} | {w:.0%} | {p_above:.0%} | {ratio:.2f} |')


if __name__ == '__main__':
    main(*sys.argv[1:])
