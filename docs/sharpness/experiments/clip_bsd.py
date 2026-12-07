"""BSD ±7 window test for today's metric and section 23's pick only.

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

import metrics as m
from bsd_analyse import window_test


def score(args):
    seq, blur_path = args
    blur = m.load_luma(blur_path)
    sharp = m.load_luma(blur_path.replace('/Blur/', '/Sharp/'))
    return seq, int(os.path.basename(blur_path).split('.')[0]), {
        'gt_ssim': m.ssim(blur, m.match_photometry(blur, sharp)),
        'crete': m.crete(blur),
        'log_sharpness': m.log_sharpness(blur),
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
    for name in ('crete', 'log_sharpness'):
        r = window_test(data, name, 7)
        print(f"| {name} | {r['hit']:.0%} | {r['removed']:.0%} |")


if __name__ == '__main__':
    main(sys.argv[1])
