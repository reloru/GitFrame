"""Synthetic blur on a real clip, applied before re-encoding.

    python3 -I clip_synth.py CLIP.mp4 WORK_DIR

Every frame of CLIP gets an added blur level drawn at random from LEVELS
(pixels of straight motion blur), then the whole sequence is re-encoded with
the source's settings, so neighbouring frames differ in content, frame type
and blur the way they do in a real file. Blurring the decoded frames alone
would leave compression identical across levels, which flatters every
metric. Two versions:

- shake: the blur covers the whole frame, in a random direction per frame;
- subject: the same blur inside a soft-edged ellipse covering about a fifth
  of the frame, moved every 12 frames; the rest of the frame is untouched.

Writes WORK_DIR/{shake,subject}.npz with the decoded RGB frames, the blur
level and frame type of each frame, and prints how well the blur survived
the encode (mean SSIM of each decoded frame to its blurred and to its
unblurred original).
"""
import json
import os
import subprocess
import sys

import numpy as np
from scipy import ndimage

import metrics as m

LEVELS = [0, 1, 2, 3]
SEED = 20261207
BITRATE = '4840k'
STRETCH = 12


def probe(path):
    out = subprocess.run(
        ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
         'stream=width,height,r_frame_rate', '-of', 'json', path],
        capture_output=True, check=True, text=True).stdout
    s = json.loads(out)['streams'][0]
    num, den = s['r_frame_rate'].split('/')
    return s['width'], s['height'], f'{num}/{den}'


def decode(path, width, height):
    raw = subprocess.run(
        ['ffmpeg', '-v', 'error', '-i', path, '-map', '0:v:0', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
        capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, height, width, 3)


def frame_types(path):
    out = subprocess.run(
        ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'frame=pict_type',
         '-of', 'csv=p=0', path], capture_output=True, check=True, text=True).stdout
    return np.array([line.strip().strip(',') for line in out.split('\n') if line.strip()])


def encode(frames, rate, path, extra=()):
    n, h, w, _ = frames.shape
    proc = subprocess.Popen(
        ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', rate,
         '-i', '-', '-c:v', 'libx264', '-profile:v', 'high', '-preset', 'medium', '-b:v', BITRATE,
         '-pix_fmt', 'yuv420p', *extra, path], stdin=subprocess.PIPE)
    proc.stdin.write(np.ascontiguousarray(frames).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError('ffmpeg failed')


def motion_kernel(length, angle):
    """A straight line of `length` px at `angle`, anti-aliased by bilinear splatting."""
    if length <= 0:
        return np.ones((1, 1))
    r = int(np.ceil(length / 2)) + 1
    k = np.zeros((2 * r + 1, 2 * r + 1))
    for t in np.linspace(-length / 2, length / 2, 257):
        x, y = r + t * np.cos(angle), r + t * np.sin(angle)
        x0, y0 = int(np.floor(x)), int(np.floor(y))
        fx, fy = x - x0, y - y0
        k[y0, x0] += (1 - fx) * (1 - fy)
        k[y0, x0 + 1] += fx * (1 - fy)
        k[y0 + 1, x0] += (1 - fx) * fy
        k[y0 + 1, x0 + 1] += fx * fy
    return k / k.sum()


def blur(rgb, length, angle):
    if length <= 0:
        return rgb.copy()
    k = motion_kernel(length, angle)
    f = rgb.astype(np.float32)
    out = np.stack([ndimage.convolve(f[..., c], k, mode='nearest') for c in range(3)], -1)
    return np.clip(np.round(out), 0, 255).astype(np.uint8)


def ellipse_mask(h, w, cx, cy, ax, ay):
    yy, xx = np.mgrid[0:h, 0:w]
    inside = ((xx - cx) / ax) ** 2 + ((yy - cy) / ay) ** 2 <= 1
    return ndimage.gaussian_filter(inside.astype(np.float32), 8)[..., None]


def ssim(a, b):
    """Gaussian-window SSIM on luma (Wang et al. 2004 constants)."""
    a, b = a.astype(np.float64), b.astype(np.float64)
    g = lambda x: ndimage.gaussian_filter(x, 1.5)
    ma, mb = g(a), g(b)
    va, vb, cov = g(a * a) - ma * ma, g(b * b) - mb * mb, g(a * b) - ma * mb
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    return float((((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma * ma + mb * mb + c1) * (va + vb + c2))).mean())


def main(clip, work):
    os.makedirs(work, exist_ok=True)
    width, height, rate = probe(clip)
    src = decode(clip, width, height)
    n = len(src)
    rng = np.random.default_rng(SEED)
    levels = rng.choice(LEVELS, n)
    angles = rng.uniform(0, np.pi, n)
    area = 0.2 * width * height
    ax = np.sqrt(area / np.pi * 0.75)
    ay = area / np.pi / ax
    centres = [(rng.uniform(ax, width - ax), rng.uniform(ay, height - ay)) for _ in range(0, n, STRETCH)]

    for name in ('shake', 'subject'):
        blurred = np.empty_like(src)
        for i in range(n):
            b = blur(src[i], levels[i], angles[i])
            if name == 'subject':
                cx, cy = centres[i // STRETCH]
                mask = ellipse_mask(height, width, cx, cy, ax, ay)
                b = np.round(mask * b + (1 - mask) * src[i]).astype(np.uint8)
            blurred[i] = b
        path = os.path.join(work, f'{name}.mp4')
        encode(blurred, rate, path)
        dec = decode(path, width, height)
        types = frame_types(path)
        assert len(dec) == n and len(types) == n
        np.savez(os.path.join(work, f'{name}.npz'), frames=dec, levels=levels, types=types)

        print(f'## {name}: frame types', {t: int((types == t).sum()) for t in 'IPB'})
        print('| level | frames | SSIM decoded to its blurred original | to its unblurred original |')
        print('|---|---|---|---|')
        for lv in LEVELS:
            idx = np.flatnonzero(levels == lv)[::5]
            s_own = np.mean([ssim(m.luma(dec[i]), m.luma(blurred[i])) for i in idx])
            s_src = np.mean([ssim(m.luma(dec[i]), m.luma(src[i])) for i in idx])
            print(f'| {lv} px | {(levels == lv).sum()} | {s_own:.3f} | {s_src:.3f} |')
        print()


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
