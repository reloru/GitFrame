"""Focus peaking: show where a frame is sharp.

    python3 -I peaking.py DATA_DIR results/peaking.jpg

Marks edges that are steep for their contrast: slope over the local range
(max - min in a 9 px neighbourhood). A step blurred over w pixels has a slope
of about range / w, so the ratio is about 1 / w whatever the contrast, and
one fixed threshold means "edges crisper than about 4 px at this size". A
threshold relative to each frame's own gradients would light up the same
share of every frame, sharp or not, which is no use for checking focus.
The same function is timed in JavaScript by browser/js_costs.mjs.
"""
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

import metrics as m

THRESHOLD = 0.25
MIN_RANGE = 24


def crisp_mask(y):
    gx = ndimage.sobel(y, 1, mode='nearest') / 8
    gy = ndimage.sobel(y, 0, mode='nearest') / 8
    slope = np.hypot(gx, gy)
    rng = ndimage.maximum_filter(y, 9) - ndimage.minimum_filter(y, 9)
    return (rng >= MIN_RANGE) & (slope / np.maximum(rng, 1) >= THRESHOLD)


def overlay(path, label):
    rgb = np.asarray(Image.open(path).convert('RGB'))
    small = np.asarray(Image.fromarray(rgb).resize((512, 288), Image.BILINEAR)).astype(np.float32)
    mask = crisp_mask(m.luma(small))
    out = small * 0.55
    out[mask] = [60, 255, 120]
    img = Image.fromarray(out.astype(np.uint8))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 512, 18], fill=(0, 0, 0))
    d.text((6, 3), f'{label}: {mask.mean():.1%} of pixels on crisp edges', fill=(255, 230, 120))
    return img


def main(data, out):
    base = f'{data}/Real-Blurred-Videos/blur_video_006'
    a = overlay(f'{base}/0006.png', 'frame 6')
    b = overlay(f'{base}/0007.png', 'frame 7')
    sheet = Image.new('RGB', (1024, 288))
    sheet.paste(a, (0, 0))
    sheet.paste(b, (512, 0))
    sheet.save(out, quality=80)
    print(out)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
