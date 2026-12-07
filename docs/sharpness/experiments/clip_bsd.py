"""BSD ±7 window test for today's metric and section 23's pick only.

Also two checks on why the pick loses here (section 24), neither of them a
candidate: the pick after the same 3×3 median today's metric uses (is it
grain?); the ratio of LoG energy at 1 px to 2 px, which like today's metric
doesn't change when contrast does (is it contrast?); and LoG energy at 2 and
3 px (is BSD's blur, several pixels long, too coarse for a 1 px measure?);
and the second derivative's energy along each axis, keeping the weaker axis
the way today's metric keeps the blurrier one (is it the direction of the
shake?).

    python3 clip_bsd.py DATA_DIR

Same ground truth (SSIM to the sharp twin after matching brightness) and
the same window test as bsd_scores.py and bsd_analyse.py, at BSD's native
640 px, without scoring every other candidate.
"""
import glob
import os
import sys
from collections import defaultdict
from multiprocessing import Pool

import numpy as np
from scipy import ndimage

import metrics as m
from bsd_analyse import window_test


def worse_axis(y, sigma=1.0):
    f = y.astype(np.float64)
    ex = float(((sigma * sigma * ndimage.gaussian_filter(f, sigma, order=(0, 2))) ** 2).mean())
    ey = float(((sigma * sigma * ndimage.gaussian_filter(f, sigma, order=(2, 0))) ** 2).mean())
    return float(np.log(min(ex, ey)))


def score(args):
    seq, blur_path = args
    blur = m.load_luma(blur_path)
    sharp = m.load_luma(blur_path.replace('/Blur/', '/Sharp/'))
    return seq, int(os.path.basename(blur_path).split('.')[0]), {
        'gt_ssim': m.ssim(blur, m.match_photometry(blur, sharp)),
        'crete': m.crete(blur),
        'log_sharpness': m.log_sharpness(blur),
        'log_sharpness_median': m.log_sharpness(ndimage.median_filter(blur, size=3, mode='nearest')),
        'band_ratio': float(m.log_energy(blur, 1.0).mean() / m.log_energy(blur, 2.0).mean()),
        'log_sharpness_2': m.log_sharpness(blur, 2.0),
        'log_sharpness_3': m.log_sharpness(blur, 3.0),
        'worse_axis': worse_axis(blur),
    }


def main(data):
    jobs = [(os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(p)))), p)
            for p in sorted(glob.glob(os.path.join(data, 'BSD_2ms16ms/test/*/Blur/RGB/*.png')))]
    with Pool(4) as pool:
        rows = pool.map(score, jobs, chunksize=8)
    seqs = defaultdict(list)
    for seq, frame, row in rows:
        seqs[seq].append((frame, row))
    data = {seq: {k: np.array([r[k] for _, r in sorted(rs)], dtype=float) for k in rs[0][1]}
            for seq, rs in seqs.items()}
    print(f'{len(rows)} frames, {len(data)} sequences\n')
    print("| measure | picks within 0.01 SSIM of the sharpest | share of a random pick's shortfall removed |")
    print('|---|---|---|')
    for name in ('crete', 'log_sharpness', 'log_sharpness_median', 'band_ratio', 'log_sharpness_2', 'log_sharpness_3', 'worse_axis'):
        r = window_test(data, name, 7)
        print(f"| {name} | {r['hit']:.0%} | {r['removed']:.0%} |")


if __name__ == '__main__':
    main(sys.argv[1])
