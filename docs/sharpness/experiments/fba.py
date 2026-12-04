"""Does merging neighbouring frames give a sharper still than the best single frame?

    python3 -I fba.py DATA_DIR [CACHE.json] > results/merge.md

Fourier burst accumulation (Delbracio & Sapiro, "Hand-held video deblurring
via efficient Fourier aggregation", IEEE TCI 2015; "Burst deblurring",
CVPR 2015). Hand shake blurs each frame along a different direction, and
blur only ever removes frequencies: in each frame, the frequencies across its
smear survive. After aligning the frames, the merge takes every frequency
mostly from the frames where it is strongest:

    w_i(f) = |F_i(f)|^p / sum_j |F_j(f)|^p,   F(f) = sum_i w_i(f) F_i(f)

with |F_i| lightly smoothed and p = 11 as in the paper. Done per overlapping
tile, so alignment can be local (hand-held video is never one rigid shift).
Tiles that don't match the reference after alignment (a moving subject, a
failed alignment) are left out, so the merge falls back to the reference
frame instead of ghosting.

Ground truth is the BSD sharp twin of the reference frame: the merge has to
reproduce the moment the user picked, not a neighbouring one.
"""
import glob
import os
import sys

import numpy as np
from scipy import ndimage

import metrics as m

TILE = 128
STEP = TILE // 2
PAD = 16
P = 11
HANN = np.outer(np.hanning(TILE + 1)[:-1], np.hanning(TILE + 1)[:-1])


def phase_shift(a, b, window=None, cutoff=0.12):
    """Sub-pixel (dy, dx) moving b onto a, and the correlation peak height.

    Only frequencies below `cutoff` cycles per pixel vote: the two frames are
    blurred differently, so their fine detail disagrees even when aligned,
    while coarse structure survives any blur and pins the shift down.
    """
    if window is not None:
        a, b = a * window, b * window
    fa = np.fft.fft2(a - a.mean())
    fb = np.fft.fft2(b - b.mean())
    r = fa * np.conj(fb)
    r /= np.maximum(np.abs(r), 1e-9)
    ky = np.fft.fftfreq(a.shape[0])[:, None]
    kx = np.fft.fftfreq(a.shape[1])[None, :]
    weight = np.exp(-(kx * kx + ky * ky) / (2 * cutoff * cutoff))
    r *= weight
    c = np.fft.ifft2(r).real / weight.mean()  # a perfect match still peaks at 1
    iy, ix = np.unravel_index(np.argmax(c), c.shape)
    h, w = c.shape

    def para(cm, c0, cp):
        d = cm - 2 * c0 + cp
        return 0.0 if abs(d) < 1e-12 else 0.5 * (cm - cp) / d

    dy = iy + para(c[(iy - 1) % h, ix], c[iy, ix], c[(iy + 1) % h, ix])
    dx = ix + para(c[iy, (ix - 1) % w], c[iy, ix], c[iy, (ix + 1) % w])
    dy = dy - h if dy > h / 2 else dy
    dx = dx - w if dx > w / 2 else dx
    return dy, dx, c[iy, ix]


def fourier_shift(tile, dy, dx):
    ky = np.fft.fftfreq(tile.shape[0])[:, None]
    kx = np.fft.fftfreq(tile.shape[1])[None, :]
    return np.fft.ifft2(np.fft.fft2(tile) * np.exp(-2j * np.pi * (ky * dy + kx * dx))).real


def merge(frames, ref, p=P, smooth=2.0, check=0.95, min_peak=0.15):
    """Fourier burst accumulation of `frames` onto frames[ref]. Returns the merged image and the share of tiles merged."""
    h, w = frames[ref].shape
    pad = TILE
    padded = [np.pad(f.astype(np.float64), pad, mode='reflect') for f in frames]
    # Global shifts first, on small copies, so the per-tile search stays small.
    small = [m.downscale(f, 160) for f in frames]
    scale = w / small[0].shape[1]
    glob_shift = []
    for f in small:
        dy, dx, _ = phase_shift(small[ref], f)
        glob_shift.append((dy * scale, dx * scale))
    out = np.zeros((h, w))
    norm = np.zeros((h, w))
    used = total = 0
    ys = list(range(0, h - TILE + 1, STEP))
    xs = list(range(0, w - TILE + 1, STEP))
    if ys[-1] != h - TILE:
        ys.append(h - TILE)
    if xs[-1] != w - TILE:
        xs.append(w - TILE)
    for ty in ys:
        for tx in xs:
            r = padded[ref][pad + ty:pad + ty + TILE, pad + tx:pad + tx + TILE]
            spectra = [np.fft.fft2(r * HANN)]
            for i, f in enumerate(padded):
                if i == ref:
                    continue
                total += 1
                gy, gx = glob_shift[i]
                oy, ox = int(round(ty - gy)), int(round(tx - gx))
                if not (PAD - pad <= oy <= h - TILE + pad - PAD and PAD - pad <= ox <= w - TILE + pad - PAD):
                    continue  # the frame moved too far to cover this tile
                big = f[pad + oy - PAD:pad + oy + TILE + PAD, pad + ox - PAD:pad + ox + TILE + PAD]
                cand = big[PAD:-PAD, PAD:-PAD]
                dy, dx, peak = phase_shift(r, cand, HANN)
                if abs(dy) > PAD - 2 or abs(dx) > PAD - 2 or peak < min_peak:
                    continue
                aligned = fourier_shift(big, dy, dx)[PAD:-PAD, PAD:-PAD]
                # Consistency on low-passed copies: blur differs between frames, structure must not.
                lr = ndimage.gaussian_filter(r, 3)
                la = ndimage.gaussian_filter(aligned, 3)
                corr = np.corrcoef((lr * HANN).ravel(), (la * HANN).ravel())[0, 1]
                if corr < check:
                    continue
                used += 1
                spectra.append(np.fft.fft2(aligned * HANN))
            mags = [ndimage.gaussian_filter(np.abs(s), smooth, mode='wrap') for s in spectra]
            if len(spectra) == 1 or p == 0:
                merged = spectra[0] if len(spectra) == 1 else np.mean(spectra, axis=0)
            else:
                logs = np.array([p * np.log(np.maximum(mg, 1e-12)) for mg in mags])
                weights = np.exp(logs - logs.max(axis=0))
                merged = np.sum(weights * np.array(spectra), axis=0) / weights.sum(axis=0)
            out[ty:ty + TILE, tx:tx + TILE] += np.fft.ifft2(merged).real
            norm[ty:ty + TILE, tx:tx + TILE] += HANN
    norm = np.maximum(norm, 1e-6)
    # Borders the Hann windows barely cover: keep the reference there.
    weak = norm < 0.25
    result = out / norm
    result[weak] = frames[ref][weak]
    return result.astype(np.float32), used / max(total, 1)


def unsharp(img, sigma=1.0, amount=0.5):
    return img + amount * (img - ndimage.gaussian_filter(img, sigma))


def evaluate(data, radius_list=(2, 3), every=10):
    """BSD: merge around each reference frame; also merge onto the sharpest frame nearby."""
    rows = []
    for seq_dir in sorted(glob.glob(os.path.join(data, 'BSD_2ms16ms/test/*'))):
        paths = sorted(glob.glob(os.path.join(seq_dir, 'Blur/RGB/*.png')))
        blur = [m.load_luma(p) for p in paths]
        sharp = [m.load_luma(p.replace('/Blur/', '/Sharp/')) for p in paths]
        for c in range(3, len(blur) - 3, every):
            truth = m.match_photometry(blur[c], sharp[c])
            row = {'seq': os.path.basename(seq_dir), 'frame': c, 'single': m.ssim(blur[c], truth),
                   'single_psnr': m.psnr(blur[c], truth), 'single_sharpened': m.ssim(unsharp(blur[c]), truth)}
            # The sharpest frame within +/-3 by today's metric, judged against its own twin.
            pick = max(range(c - 3, c + 4), key=lambda i: m.crete(m.downscale(blur[i], 320)))
            pick_truth = m.match_photometry(blur[pick], sharp[pick])
            row['nearby_pick'] = m.ssim(blur[pick], pick_truth)
            merged, share = merge(blur[c - 3:c + 4], pick - (c - 3))
            row['pick_fba'] = m.ssim(merged, pick_truth)
            row['pick_fba_used'] = share
            for rad in radius_list:
                win = blur[c - rad:c + rad + 1]
                merged, share = merge(win, rad)
                row[f'fba{rad}'] = m.ssim(merged, truth)
                row[f'fba{rad}_psnr'] = m.psnr(merged, truth)
                row[f'fba{rad}_used'] = share
                if rad == 2:
                    avg, _ = merge(win, rad, p=0)
                    row['mean2'] = m.ssim(avg, truth)
            rows.append(row)
        print(f'<!-- {os.path.basename(seq_dir)}: {len(rows)} -->', file=sys.stderr, flush=True)
    return rows


def h264_roundtrip(frames, bitrate='600k'):
    """Encode frames as a phone would (bitrate scaled to 320x240 by pixel count) and decode them again."""
    import subprocess
    import tempfile
    h, w = frames[0].shape
    raw = np.clip(np.stack(frames), 0, 255).astype(np.uint8).tobytes()
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, 'clip.mp4')
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gray', '-s', f'{w}x{h}',
                        '-r', '30', '-i', '-', '-c:v', 'libx264', '-b:v', bitrate, '-g', '30', '-pix_fmt', 'yuv420p', out],
                       input=raw, check=True)
        dec = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', out, '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                             check=True, capture_output=True).stdout
    return list(np.frombuffer(dec, np.uint8).reshape(-1, h, w).astype(np.float32))


def tremor(data, trials=48):
    """Synthetic hand tremor: small random shifts, a random short smear per frame, sensor noise."""
    from synth_subject import line_kernel
    rng = np.random.default_rng(3)
    paths = sorted(glob.glob(os.path.join(data, 'BSD_2ms16ms/test/*/Sharp/RGB/*.png')))[::25][:trials]
    rows = []
    for p in paths:
        clean = m.downscale(m.load_luma(p), 320, 'box').astype(np.float64)
        frames, truths = [], []
        for i in range(7):
            length, angle = rng.uniform(0, 9), rng.uniform(0, np.pi)
            dy, dx = (0.0, 0.0) if i == 3 else rng.normal(0, 1.5, 2)
            moved = ndimage.shift(clean, (dy, dx), order=3, mode='reflect')
            truths.append(moved)
            f = ndimage.convolve(moved, line_kernel(length, angle), mode='nearest') + rng.normal(0, 2, clean.shape)
            frames.append(f.astype(np.float32))
        row = {}
        for tag, fr in (('lossless', frames), ('h264', h264_roundtrip(frames))):
            merged, share = merge(fr, 3)
            best = max(range(7), key=lambda i: m.crete(fr[i]))
            onto_best, best_share = merge(fr, best)
            row[f'{tag}_single'] = m.ssim(fr[3], clean)
            row[f'{tag}_best'] = m.ssim(fr[best], truths[best])
            row[f'{tag}_fba'] = m.ssim(merged, clean)
            row[f'{tag}_used'] = share
            row[f'{tag}_best_fba'] = m.ssim(onto_best, truths[best])
            row[f'{tag}_best_used'] = best_share
        rows.append(row)
    return rows


def main(data, cache=None):
    import json
    if cache and os.path.exists(cache):
        with open(cache) as f:
            trem, rows = json.load(f)
    else:
        trem = tremor(data)
        rows = evaluate(data)
        if cache:
            with open(cache, 'w') as f:
                json.dump([trem, rows], f)

    print('# Merging neighbouring frames (Fourier burst accumulation)\n')
    print('Produced by `fba.py`. SSIM on luma throughout.\n')
    print('## Synthetic hand tremor\n')
    print(f'{len(trem)} sharp BSD frames shrunk to 320 px (which also removes most of their noise) are the clean')
    print('scene. Each makes 7 frames: a random shift (1.5 px standard deviation), a random smear of 0-9 px')
    print('in any direction, noise of 2 levels; the middle frame is the one asked for. Then the same with the')
    print('7 frames through H.264 at a phone-like rate (scaled to 320x240). Each still is compared with the')
    print('clean scene where its reference frame sits.\n')
    print('| frames | the middle frame | FBA onto the middle frame | sharpest of the 7 (today\'s metric) | FBA onto the sharpest |')
    print('|---|---|---|---|---|')
    tc = lambda k: np.array([r[k] for r in trem])
    for tag, label in (('lossless', 'lossless'), ('h264', 'H.264, phone-like rate')):
        print(f'| {label} | {tc(f"{tag}_single").mean():.3f} | {tc(f"{tag}_fba").mean():.3f} | '
              f'{tc(f"{tag}_best").mean():.3f} | {tc(f"{tag}_best_fba").mean():.3f} |')
    print()
    print('| frames | FBA onto the middle: better / worst change | FBA onto the sharpest: better / worst change |')
    print('|---|---|---|')
    for tag, label in (('lossless', 'lossless'), ('h264', 'H.264, phone-like rate')):
        a = tc(f'{tag}_fba') - tc(f'{tag}_single')
        b = tc(f'{tag}_best_fba') - tc(f'{tag}_best')
        print(f'| {label} | {np.mean(a > 0):.0%} / {a.min():+.3f} | {np.mean(b > 0):.0%} / {b.min():+.3f} |')
    print()

    col = lambda k: np.array([r[k] for r in rows])
    ref = col('single')
    pick = col('nearby_pick')
    print('## Real camera motion (BSD)\n')
    print(f'BSD 2ms/16ms test split, {len(rows)} reference frames (every 10th frame of 8 sequences), 640x480.')
    print('Stills built on the reference frame are compared with its sharp twin; stills built on the sharpest')
    print('frame within +/-3 with that frame\'s twin.\n')
    print('| still | mean SSIM | better than its base frame | tiles merged |')
    print('|---|---|---|---|')
    print(f'| the reference frame as captured | {ref.mean():.3f} | | |')
    print(f'| the reference frame, sharpened (unsharp mask) | {col("single_sharpened").mean():.3f} | {np.mean(col("single_sharpened") > ref):.0%} | |')
    print(f'| plain average of +/-2 aligned frames | {col("mean2").mean():.3f} | {np.mean(col("mean2") > ref):.0%} | |')
    print(f'| FBA of +/-2 onto the reference | {col("fba2").mean():.3f} | {np.mean(col("fba2") > ref):.0%} | {col("fba2_used").mean():.0%} |')
    print(f'| FBA of +/-3 onto the reference | {col("fba3").mean():.3f} | {np.mean(col("fba3") > ref):.0%} | {col("fba3_used").mean():.0%} |')
    print(f'| the sharpest frame within +/-3 (today\'s metric) | {pick.mean():.3f} | {np.mean(pick > ref):.0%} vs the reference | |')
    print(f'| FBA of the same 7 frames onto that sharpest frame | {col("pick_fba").mean():.3f} | {np.mean(col("pick_fba") > pick):.0%} vs that frame | {col("pick_fba_used").mean():.0%} |')
    print()
    print(f'PSNR: reference {col("single_psnr").mean():.2f} dB, FBA +/-2 {col("fba2_psnr").mean():.2f} dB, '
          f'FBA +/-3 {col("fba3_psnr").mean():.2f} dB.')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
