"""When only part of the picture matters: whole-frame score against region scores.

    python3 -I synth_subject.py DATA_DIR > results/subject.md

BSD is camera shake, which blurs everything equally, so a whole-frame score
is the right tool there. These synthetic windows of 15 frames cover the
cases where it isn't (backgrounds and subjects are BSD sharp frames, so the
texture is real; the blur is drawn on):

  A. steady shot, moving subject: background sharp in every frame, the
     subject smeared by a different amount in each (a runner past a tripod);
  B. tracking pan: the subject sharp to a varying degree, the background
     smeared by an unrelated, larger amount (panning with a cyclist);
  C. portrait-style: background defocused in every frame, camera shake
     (same on subject and background) varies.

The question each time: which frame has the sharpest *subject*? A pick is
scored by how much of a random pick's excess subject blur it removes.
"""
import glob
import os
import sys

import numpy as np
from scipy import ndimage

import metrics as m

RNG = np.random.default_rng(7)
FRAMES = 15
TRIALS = 200
H, W = 240, 320  # analysis size: 320 px holds up on BSD (bsd_analyse.py)


def line_kernel(length, angle):
    if length < 1:
        return np.ones((1, 1))
    n = int(np.ceil(length)) | 1
    k = np.zeros((n, n))
    c = n // 2
    for t in np.linspace(-length / 2, length / 2, int(length * 4) + 1):
        y = int(round(c + t * np.sin(angle)))
        x = int(round(c + t * np.cos(angle)))
        k[y, x] += 1
    return k / k.sum()


def smear(img, length, angle):
    return ndimage.convolve(img, line_kernel(length, angle), mode='nearest')


def tile_crete(y, tile, keep, min_std=4.0):
    """Mean score of the `keep` sharpest tiles that have some detail."""
    s = ndimage.median_filter(y, size=3, mode='nearest')
    vals = []
    for ty in range(0, y.shape[0] - tile + 1, tile // 2):
        for tx in range(0, y.shape[1] - tile + 1, tile // 2):
            t = s[ty:ty + tile, tx:tx + tile]
            if t.std() < min_std:
                continue
            v = m.crete(t, median=False)
            if v is not None:
                vals.append(v)
    if not vals:
        return np.nan
    vals.sort(reverse=True)
    return float(np.mean(vals[:keep]))


def best_tile_consensus(frames, tile=64):
    """Region chosen once per window: the tile position that is sharpest on average across all frames,
    then every frame is scored on that region. Fixes the region so frames are compared on like content."""
    stacks = []
    pos = [(ty, tx) for ty in range(0, H - tile + 1, tile // 2) for tx in range(0, W - tile + 1, tile // 2)]
    meds = [ndimage.median_filter(f, size=3, mode='nearest') for f in frames]
    for ty, tx in pos:
        vals = []
        for s in meds:
            t = s[ty:ty + tile, tx:tx + tile]
            v = m.crete(t, median=False) if t.std() >= 4 else None
            vals.append(np.nan if v is None else v)
        stacks.append(vals)
    stacks = np.array(stacks)  # positions x frames
    # Rank positions by their best frame's score: where something in the window gets sharp.
    order = np.argsort(-np.nanmax(np.nan_to_num(stacks, nan=-1), axis=1))
    top = order[:4]
    return np.nanmean(stacks[top], axis=0)


def make_window(case, backgrounds):
    bg = backgrounds[RNG.integers(len(backgrounds))]
    sub_src = backgrounds[RNG.integers(len(backgrounds))]
    sh, sw = 110, 110
    sy, sx = RNG.integers(0, sub_src.shape[0] - sh), RNG.integers(0, sub_src.shape[1] - sw)
    subject = sub_src[sy:sy + sh, sx:sx + sw]
    yy, xx = np.mgrid[:sh, :sw]
    mask = (((yy - sh / 2) / (sh / 2)) ** 2 + ((xx - sw / 2) / (sw / 2.4)) ** 2) <= 1
    oy, ox = RNG.integers(20, H - sh - 20), RNG.integers(20, W - sw - 60)
    angle = RNG.uniform(0, np.pi)
    if case == 'C':
        bg = ndimage.gaussian_filter(bg, 2.5)
    frames, subject_blur = [], []
    for i in range(FRAMES):
        if case == 'A':
            b_bg, b_sub = 0.0, RNG.uniform(0, 14)
        elif case == 'B':
            b_bg, b_sub = RNG.uniform(6, 20), RNG.uniform(0, 6)
        else:
            b_bg = b_sub = RNG.uniform(0, 8)
        dx = i * 3 if case == 'A' else 0  # the subject moves in A; in B the camera follows it
        frame = smear(bg, b_bg, angle) if case != 'C' else smear(bg, b_bg, angle)
        sub = smear(subject, b_sub, angle if case == 'B' else 0.0)
        region = frame[oy:oy + sh, ox + dx:ox + dx + sw]
        region[mask] = sub[mask]
        frame = frame + RNG.normal(0, 1.5, frame.shape)
        frames.append(frame.astype(np.float32))
        subject_blur.append(b_sub)
    tap = (oy + sh // 2, ox + sw // 2)  # where a user would tap on the middle frame
    return frames, np.array(subject_blur), tap


def tap_score(f, tap, half):
    y, x = tap
    return m.crete(f[max(0, y - half):y + half, max(0, x - half):x + half])


def main(data):
    paths = sorted(glob.glob(os.path.join(data, 'BSD_2ms16ms/test/*/Sharp/RGB/*.png')))[::25]
    backgrounds = [m.downscale(m.load_luma(p), 320) for p in paths]
    methods = {
        'whole frame (today)': lambda fr, tap: [m.crete(f) for f in fr],
        'sharpest 10% of 64 px tiles': lambda fr, tap: [m.crete_local(f, 64, 0.1) for f in fr],
        'best 3 tiles (80 px)': lambda fr, tap: [tile_crete(f, 80, 3) for f in fr],
        'region fixed per window (4 best tile positions)': lambda fr, tap: list(best_tile_consensus(fr)),
        'tap on the subject, box half the short side (120 px)': lambda fr, tap: [tap_score(f, tap, 60) for f in fr],
        'tap on the subject, box a third of the short side (80 px)': lambda fr, tap: [tap_score(f, tap, 40) for f in fr],
    }
    print('# When only part of the picture matters\n')
    print(f'Synthetic windows of {FRAMES} frames at {W}x{H}, {TRIALS} per case, real BSD textures. Produced by `synth_subject.py`.')
    print('Each cell: share of a random pick\'s excess subject blur that the method removes (1 = always the')
    print('frame with the sharpest subject; 0 = no better than chance; below 0 = worse than chance).\n')
    print('| method | A: moving subject, steady shot | B: tracking pan | C: soft background, shake |')
    print('|---|---|---|---|')
    results = {name: {} for name in methods}
    per_case = {}
    for case in 'ABC':
        per = {name: ([], []) for name in methods}
        per_case[case] = per
        for _ in range(TRIALS):
            frames, blur, tap = make_window(case, backgrounds)
            for name, fn in methods.items():
                s = np.array([np.nan if v is None else v for v in fn(frames, tap)], float)
                pick = int(np.nanargmax(s))
                per[name][0].append(blur[pick] - blur.min())
                per[name][1].append(blur.mean() - blur.min())
        for name in methods:
            results[name][case] = 1 - np.mean(per[name][0]) / np.mean(per[name][1])
    for name in methods:
        print(f'| {name} | ' + ' | '.join(f'{results[name][c]:.0%}' for c in 'ABC') + ' |')
    print()
    print('Gap between a tap and the whole frame, with a 95% bootstrap interval over trials:\n')
    print('| tap box | A | B | C |')
    print('|---|---|---|---|')
    boot = np.random.default_rng(1)
    whole = 'whole frame (today)'
    for name in methods:
        if not name.startswith('tap'):
            continue
        cells = []
        for case in 'ABC':
            ex_t, base = map(np.array, per_case[case][name])
            ex_w = np.array(per_case[case][whole][0])
            diffs = []
            for _ in range(2000):
                i = boot.integers(0, len(base), len(base))
                diffs.append((1 - ex_t[i].mean() / base[i].mean()) - (1 - ex_w[i].mean() / base[i].mean()))
            lo, hi = np.percentile(diffs, [2.5, 97.5])
            gap = results[name][case] - results[whole][case]
            cells.append(f'{gap:+.0%} ({lo:+.0%} to {hi:+.0%})')
        print(f'| {name.split(", ")[1]} | ' + ' | '.join(cells) + ' |')


if __name__ == '__main__':
    main(sys.argv[1])
