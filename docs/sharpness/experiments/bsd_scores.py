"""Score every BSD frame with every candidate metric, next to its ground truth.

    python3 -I bsd_scores.py DATA_DIR OUT.csv

Ground truth for a blurred frame is how close it is to its sharp twin (SSIM
and PSNR on luma, after fitting the twin's brightness to the blurred frame).
Metrics see only the blurred frame, as the app would, at its native 640 px
and at smaller analysis sizes (shrunk the way a canvas shrinks a video).
"""
import csv
import glob
import os
import sys
from multiprocessing import Pool

import numpy as np

import metrics as m

SIZES = [640, 320, 213, 160, 107, 80]
SIZE_METRICS = ['crete', 'tenengrad_med', 'grad_top', 'lapvar_med']


def score(args):
    seq, blur_path, sharp_path = args
    blur = m.load_luma(blur_path)
    sharp = m.load_luma(sharp_path)
    ref = m.match_photometry(blur, sharp)
    row = {
        'seq': seq,
        'frame': int(os.path.basename(blur_path).split('.')[0]),
        'gt_ssim': m.ssim(blur, ref),
        'gt_psnr': m.psnr(blur, ref),
    }
    for name, fn in m.CANDIDATES.items():
        row[name] = fn(blur)
    for size in SIZES[1:]:
        for method in ('bilinear', 'box'):
            small = m.downscale(blur, size, method)
            for name in SIZE_METRICS:
                row[f'{name}@{size}{method[0:3]}'] = m.CANDIDATES[name](small)
    axes = m.crete_axes(blur)
    for k, v in axes.items():
        row[f'axis_{k}'] = v
    return row


def main(data, out):
    jobs = []
    for seq_dir in sorted(glob.glob(os.path.join(data, 'BSD_2ms16ms/test/*'))):
        seq = os.path.basename(seq_dir)
        for blur_path in sorted(glob.glob(os.path.join(seq_dir, 'Blur/RGB/*.png'))):
            sharp_path = blur_path.replace('/Blur/', '/Sharp/')
            if os.path.exists(sharp_path):
                jobs.append((seq, blur_path, sharp_path))
    with Pool(4) as pool:
        rows = pool.map(score, jobs, chunksize=8)
    rows.sort(key=lambda r: (r['seq'], r['frame']))
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f'{len(rows)} frames -> {out}')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
