"""Score the owner's clip and its synthetic versions; run the section 22 tests.

    python3 clip_eval.py CLIP.mp4 WORK_DIR [labels.json ...]

WORK_DIR holds shake.npz and subject.npz from clip_synth.py. Scores are
cached in WORK_DIR/scores.npz (delete it after changing a candidate).
Prints markdown tables: pairs by blur gap, the ±3 window, the frame-type
check, the real labels (with a 95% bootstrap interval), and the real
clip's P/B swing.
"""
import json
import os
import sys
from multiprocessing import Pool

import numpy as np
from scipy import ndimage

import metrics as m
from clip_synth import decode, frame_types, probe

MAX_EDGE = 1024
MIN_RANGE = 24
STEEP = 0.25


def steepness(y):
    """Slope over the local 9 px range, at pixels on an edge (range >= MIN_RANGE)."""
    gx = ndimage.sobel(y, 1, mode='nearest') / 8
    gy = ndimage.sobel(y, 0, mode='nearest') / 8
    slope = np.hypot(gx, gy)
    rng = ndimage.maximum_filter(y, 9) - ndimage.minimum_filter(y, 9)
    edge = rng >= MIN_RANGE
    return (slope[edge] / rng[edge]) if edge.any() else None


def crisp_share(y):
    r = steepness(y)
    return None if r is None else float((r >= STEEP).mean())


def steep_p90(y):
    r = steepness(y)
    return None if r is None else float(np.percentile(r, 90))


CANDIDATES = {
    'today (crete)': lambda y: m.crete(y, True),
    'crete, no median': lambda y: m.crete(y, False),
    'laplacian variance': lambda y: m.lap_var(y, False),
    'tenengrad': lambda y: m.tenengrad(y, False),
    'crete, sharpest tenth of blocks': m.crete_local,
    'edge steepness, share >= 0.25': crisp_share,
    'edge steepness, 90th pct': steep_p90,
    'edge steepness, top-contrast mean': m.edge_width,
    'LoG energy 1.0 (section 23 pick)': m.log_sharpness,
}


def score_frame(rgb):
    y = m.luma(rgb)
    y = m.downscale(y, MAX_EDGE)
    return [np.nan if (v := fn(y)) is None else v for fn in CANDIDATES.values()]


def score_all(frames):
    with Pool(4) as pool:
        return np.array(pool.map(score_frame, list(frames), chunksize=8))


def better(sa, sb):
    """1 if a scores higher, 0.5 for a tie, 0 if lower."""
    return 1.0 if sa > sb else 0.5 if sa == sb else 0.0


def pairs_by_gap(s, levels, reach=3):
    out = {}
    n = len(s)
    for i in range(n):
        for j in range(i + 1, min(n, i + reach + 1)):
            if levels[i] == levels[j]:
                continue
            sharp, soft = (i, j) if levels[i] < levels[j] else (j, i)
            out.setdefault(abs(int(levels[i]) - int(levels[j])), []).append(better(s[sharp], s[soft]))
    return {g: float(np.mean(v)) for g, v in sorted(out.items())}


def window(s, levels, k=3):
    hits, chance = [], []
    for c in range(k, len(s) - k):
        w = slice(c - k, c + k + 1)
        lv = levels[w]
        best = lv.min()
        hits.append(lv[int(np.argmax(s[w]))] == best)
        chance.append(float((lv == best).mean()))
    return float(np.mean(hits)), float(np.mean(chance))


def p_over_b(s, types, levels=None, reach=3):
    out = []
    n = len(s)
    for i in range(n):
        for j in range(i + 1, min(n, i + reach + 1)):
            if levels is not None and levels[i] != levels[j]:
                continue
            if {types[i], types[j]} != {'P', 'B'}:
                continue
            p, b = (i, j) if types[i] == 'P' else (j, i)
            out.append(better(s[p], s[b]))
    return float(np.mean(out))


def labels_test(s, labels, strength=1):
    got = [better(s[r['sharper']], s[r['a'] if r['sharper'] == r['b'] else r['b']])
           for r in labels if r['sharper'] is not None and r['strength'] >= strength]
    return float(np.mean(got)), len(got)


def bootstrap(s, labels, n=10000, seed=1):
    """95% interval on the labels test, resampling the visible pairs."""
    got = np.array([better(s[r['sharper']], s[r['a'] if r['sharper'] == r['b'] else r['b']])
                    for r in labels if r['sharper'] is not None])
    rng = np.random.default_rng(seed)
    means = got[rng.integers(0, len(got), (n, len(got)))].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def same_spread(s, labels):
    """Median |score difference| on 'no visible difference' pairs over the median on visible ones."""
    same = [abs(s[r['a']] - s[r['b']]) for r in labels if r['sharper'] is None]
    vis = [abs(s[r['a']] - s[r['b']]) for r in labels if r['sharper'] is not None]
    return float(np.median(same) / max(np.median(vis), 1e-12))


def main(clip, work, *label_paths):
    cache = os.path.join(work, 'scores.npz')
    sets = {}
    for name in ('shake', 'subject'):
        z = np.load(os.path.join(work, f'{name}.npz'))
        sets[name] = (z['levels'], z['types'])
    if os.path.exists(cache):
        scores = dict(np.load(cache))
    else:
        width, height, _ = probe(clip)
        scores = {'real': score_all(decode(clip, width, height))}
        for name in sets:
            scores[name] = score_all(np.load(os.path.join(work, f'{name}.npz'))['frames'])
        np.savez(cache, **scores)
    real_types = frame_types(clip)
    label_sets = [(os.path.basename(p), json.load(open(p))) for p in label_paths]
    names = list(CANDIDATES)

    for name, (levels, types) in sets.items():
        print(f'### {name}\n')
        print('| measure | pairs, 1 px gap | 2 px | 3 px | ±3 window (chance) | same blur: P above B |')
        print('|---|---|---|---|---|---|')
        for c, cand in enumerate(names):
            s = scores[name][:, c]
            g = pairs_by_gap(s, levels)
            w, ch = window(s, levels)
            pb = p_over_b(s, types, levels)
            print(f'| {cand} | {g[1]:.0%} | {g[2]:.0%} | {g[3]:.0%} | {w:.0%} ({ch:.0%}) | {pb:.0%} |')
        print()

    print('### the real clip\n')
    head = '| measure | range over the clip | P above B, frames 1–3 apart |'
    sep = '|---|---|---|'
    for name, _ in label_sets:
        head += f' {name}: visible [95% interval] (clear) | "same" spread ÷ visible |'
        sep += '---|---|'
    print(head)
    print(sep)
    for c, cand in enumerate(names):
        s = scores['real'][:, c]
        row = f'| {cand} | {np.nanmin(s):.4g}–{np.nanmax(s):.4g} | {p_over_b(s, real_types):.0%} |'
        for _, labels in label_sets:
            acc, n = labels_test(s, labels)
            lo, hi = bootstrap(s, labels)
            acc2, n2 = labels_test(s, labels, 2)
            row += f' {acc:.0%} of {n} [{lo:.0%}–{hi:.0%}] ({acc2:.0%} of {n2}) | {same_spread(s, labels):.2f} |'
        print(row)


if __name__ == '__main__':
    main(*sys.argv[1:])
