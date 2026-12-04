"""Turn bsd_scores.csv into the tables in results/bsd_metric_validation.md.

    python3 -I bsd_analyse.py bsd_scores.csv > results/bsd_metric_validation.md

The decision the app would make is local: among the frames around here,
which is sharpest? So the main test is a sliding window: for every frame,
take the window of +/-k frames around it, let the metric pick one, and see
how far that pick falls short of the truly sharpest frame in the window
(by SSIM to the sharp twin). Content barely changes inside a window, so the
ground truth there measures blur, not scenery.
"""
import csv
import sys
from collections import defaultdict

import numpy as np
from scipy.stats import spearmanr

GT = 'gt_ssim'


def load(path):
    with open(path) as f:
        rows = list(csv.DictReader(f))
    seqs = defaultdict(list)
    for r in rows:
        seqs[r['seq']].append(r)
    out = {}
    for seq, rs in seqs.items():
        rs.sort(key=lambda r: int(r['frame']))
        cols = {}
        for key in rs[0]:
            if key in ('seq', 'frame'):
                continue
            vals = [float(r[key]) if r[key] not in ('', 'None') else np.nan for r in rs]
            cols[key] = np.array(vals)
        out[seq] = cols
    return out


def window_test(data, metric, k):
    """Mean shortfall of the metric's pick, of a random pick, and of the middle frame."""
    picked, rand, mid, hits, gains = [], [], [], [], []
    for cols in data.values():
        gt, m = cols[GT], cols[metric]
        for c in range(k, len(gt) - k):
            w = slice(c - k, c + k + 1)
            g, s = gt[w], m[w]
            if np.isnan(s).all():
                continue
            best = g.max()
            choice = int(np.nanargmax(s))
            picked.append(best - g[choice])
            rand.append(best - g.mean())
            mid.append(best - g[k])
            hits.append(best - g[choice] <= 0.01)
            gains.append(g[choice] - g[k])
    picked, rand, mid = map(np.mean, (picked, rand, mid))
    return {
        'shortfall': picked,
        'random': rand,
        'middle': mid,
        'removed': 1 - picked / rand,
        'hit': float(np.mean(hits)),
        'gain_vs_middle': float(np.mean(gains)),
    }


def pair_accuracy(data, metric, k=15, delta=0.02):
    right = total = 0
    for cols in data.values():
        gt, m = cols[GT], cols[metric]
        n = len(gt)
        for i in range(n):
            for j in range(i + 1, min(n, i + k + 1)):
                if abs(gt[i] - gt[j]) < delta or np.isnan(m[i]) or np.isnan(m[j]):
                    continue
                total += 1
                right += (gt[i] > gt[j]) == (m[i] > m[j])
    return right / max(total, 1), total


def within_and_pooled(data, metric):
    within = [spearmanr(c[GT], c[metric], nan_policy='omit')[0] for c in data.values()]
    gt = np.concatenate([c[GT] for c in data.values()])
    m = np.concatenate([c[metric] for c in data.values()])
    pooled = spearmanr(gt, m, nan_policy='omit')[0]
    return float(np.mean(within)), float(np.min(within)), float(pooled)


def main(path):
    data = load(path)
    seqs = sorted(data)
    print('# BSD: does the metric find the sharp frame?\n')
    print(f'Sequences: {", ".join(seqs)} (BSD 2ms/16ms test split), {sum(len(c[GT]) for c in data.values())} frames.')
    print('Ground truth: SSIM of each blurred frame to its sharp twin. Produced by `bsd_analyse.py`.\n')

    print('## How much a nearby frame can gain\n')
    print('Mean SSIM shortfall of the frame in the middle of a +/-k window from the sharpest frame in it,')
    print('and how often the middle frame is already within 0.01 of the best.\n')
    print('| window | middle frame short by | middle frame already best (within 0.01) |')
    print('|---|---|---|')
    for k in (3, 7, 15):
        mids, ok = [], []
        for cols in data.values():
            gt = cols[GT]
            for c in range(k, len(gt) - k):
                g = gt[c - k:c + k + 1]
                mids.append(g.max() - g[k])
                ok.append(g.max() - g[k] <= 0.01)
        print(f'| +/-{k} | {np.mean(mids):.4f} | {np.mean(ok):.0%} |')
    print()
    print('Per-sequence SSIM range (min-max over 150 frames), to show how much blur varies along a clip:\n')
    print('| ' + ' | '.join(seqs) + ' |')
    print('|' + '---|' * len(seqs))
    print('| ' + ' | '.join(f'{data[s][GT].min():.2f}-{data[s][GT].max():.2f}' for s in seqs) + ' |')
    print()

    metrics = ['crete', 'crete_raw', 'crete_local', 'lapvar', 'lapvar_med', 'tenengrad', 'tenengrad_med', 'grad_top', 'edge_width']
    print('## Picking the sharpest frame in a window, at native size (640 px)\n')
    print('"Removed" is the share of a random pick\'s shortfall that the metric removes (1 = always picks the best).')
    print('"Hit" is how often its pick is within 0.01 SSIM of the best.\n')
    print('| metric | +/-3 removed | +/-3 hit | +/-7 removed | +/-7 hit | +/-15 removed | +/-15 hit | pairs right (+/-15, clear) | Spearman within seq (mean / worst) | Spearman pooled |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    for name in metrics:
        cells = []
        for k in (3, 7, 15):
            r = window_test(data, name, k)
            cells += [f'{r["removed"]:.0%}', f'{r["hit"]:.0%}']
        acc, n = pair_accuracy(data, name)
        mean_w, worst_w, pooled = within_and_pooled(data, name)
        print(f'| {name} | ' + ' | '.join(cells) + f' | {acc:.1%} | {mean_w:.2f} / {worst_w:.2f} | {pooled:.2f} |')
    print(f'\nClear pairs: frames up to 15 apart whose SSIM differs by at least 0.02 ({pair_accuracy(data, "crete")[1]} pairs).\n')

    print('## Analysis size\n')
    print('The same window test (+/-7) with the frame shrunk before scoring. What matters is the analysis size')
    print('relative to the field of view: a phone frame shrunk to S px shows the same shake, in pixels, as a')
    print('BSD frame shrunk to S px, for the same angle of shake. "bil" shrinks like a canvas drawImage')
    print('(four-pixel bilinear, aliases), "box" averages the footprint.\n')
    sizes = [640, 320, 213, 160, 107, 80]
    for name in ['crete', 'tenengrad_med', 'grad_top', 'lapvar_med']:
        print(f'**{name}**\n')
        print('| analysis size | removed (bil) | hit (bil) | removed (box) | hit (box) |')
        print('|---|---|---|---|---|')
        for size in sizes:
            if size == 640:
                r = window_test(data, name, 7)
                print(f'| {size} (native) | {r["removed"]:.0%} | {r["hit"]:.0%} | | |')
                continue
            rb = window_test(data, f'{name}@{size}bil', 7)
            rx = window_test(data, f'{name}@{size}box', 7)
            print(f'| {size} | {rb["removed"]:.0%} | {rb["hit"]:.0%} | {rx["removed"]:.0%} | {rx["hit"]:.0%} |')
        print()

    print('## Shortlist small, confirm large\n')
    print('Score the window at a small size, keep the best 3 of 15, and choose among those at full size: three')
    print('full-size scores per window instead of fifteen.\n')
    print('| shortlist at | removed | hit |')
    print('|---|---|---|')
    for size in (213, 160, 107, 80):
        r, h = shortlist_test(data, f'crete@{size}bil', 'crete')
        print(f'| {size} px, confirm at 640 | {r:.0%} | {h:.0%} |')
    print()

    print('## How big a gap means "really sharper"?\n')
    print('Frames up to 3 apart (the same picture, near enough); when one scores higher by at least the gap,')
    print('how often is it truly sharper? Sets the threshold for suggesting a swap.\n')
    print('| score gap at least | scored at 640 px: higher one truly sharper | pairs | scored at 320 px: higher one truly sharper | pairs |')
    print('|---|---|---|---|---|')
    for margin in (0, 1, 2, 3, 5, 8):
        n, right, _ = margin_test(data, 'crete', margin)
        n3, right3, _ = margin_test(data, 'crete@320bil', margin)
        print(f'| {margin} points | {right:.0%} | {n} | {right3:.0%} | {n3} |')
    print()


def shortlist_test(data, coarse, fine, k=7, keep=3):
    """Shortlist `keep` frames by the coarse score, then pick among them by the fine score."""
    short, rand, hits = [], [], []
    for cols in data.values():
        gt, c_s, f_s = cols[GT], cols[coarse], cols[fine]
        for c in range(k, len(gt) - k):
            w = slice(c - k, c + k + 1)
            g = gt[w]
            cand = np.argsort(-c_s[w])[:keep]
            pick = cand[int(np.argmax(f_s[w][cand]))]
            short.append(g.max() - g[pick])
            rand.append(g.max() - g.mean())
            hits.append(g.max() - g[pick] <= 0.01)
    return 1 - np.mean(short) / np.mean(rand), float(np.mean(hits))


def margin_test(data, metric, margin, k=3):
    """For frames up to k apart whose scores differ by at least `margin`, how often is the higher one sharper?"""
    right = n = 0
    gains = []
    for cols in data.values():
        g, s = cols[GT], cols[metric]
        for i in range(len(g)):
            for j in range(max(0, i - k), min(len(g), i + k + 1)):
                if j != i and s[j] > s[i] and s[j] - s[i] >= margin:
                    n += 1
                    right += g[j] > g[i]
                    gains.append(g[j] - g[i])
    return n, right / max(n, 1), float(np.mean(gains))


if __name__ == '__main__':
    main(sys.argv[1])
