"""A picture of concepts 1 and 2 on a phone, drawn from a real clip's real scores.

    python3 -I mockup.py DATA_DIR results/mockup.png

Real-Blurred-Videos clip 006 (MIT licence). Every frame is scored at 512 px
with the app's metric (metrics.crete). The lane under the scrubber shows all
100 frames relative to the clip; the strip above the buttons shows the 15
frames around the playhead, and the picture is the sharpest of them, which
is where *Find sharpest* would land. The moment is the one where that frame
gains most over the playhead while at most 3 frames from it. Layout and colours follow the app's
dark theme loosely; it is a sketch, not a design.
"""
import glob
import sys

import numpy as np
from PIL import Image, ImageDraw

import metrics as m

W, H = 390, 590
BG, PANEL, TEXT, MUTED, ACCENT, GREEN = (11, 15, 20), (22, 28, 36), (230, 236, 242), (140, 150, 160), (64, 132, 255), (70, 200, 120)


def main(data, out):
    paths = sorted(glob.glob(f'{data}/Real-Blurred-Videos/blur_video_006/*.png'))
    scores = np.array([m.crete(m.downscale(m.load_luma(p), 512)) for p in paths])
    # The moment shown: where the sharpest of the 15 frames around the playhead
    # gains most over it while being at most 3 frames away (nearly the same picture).
    def gain(c):
        w = scores[c - 7:c + 8]
        b = c - 7 + int(np.argmax(w))
        return w.max() - scores[c] if abs(b - c) <= 3 else -1
    playhead = max(range(7, len(scores) - 7), key=gain)
    lo, hi = playhead - 7, playhead + 7
    window = scores[lo:hi + 1]
    best = lo + int(np.argmax(window))

    img = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((16, 14), 'GitFrame', fill=TEXT)

    # The picture: the frame Find sharpest lands on.
    frame = Image.open(paths[best]).convert('RGB').resize((W, int(W * 720 / 1280)))
    img.paste(frame, (0, 40))
    y = 40 + frame.height + 10
    d.text((16, y), f'Sharpest of 15 around here: frame {best + 1}', fill=GREEN)
    y += 24

    # Scrubber with the lane under it.
    d.rounded_rectangle([16, y + 6, W - 16, y + 10], 2, fill=(60, 70, 82))
    x = 16 + (W - 32) * best / (len(scores) - 1)
    d.ellipse([x - 12, y - 4, x + 12, y + 20], fill=ACCENT)
    y += 30
    lane_h = 26
    # The clip's own lowest to highest score, spanning at least 10 points so an
    # evenly sharp clip looks flat rather than jagged.
    lo_s, hi_s = scores.min(), max(scores.max(), scores.min() + 10)
    bar = (W - 32) / len(scores)
    for i, s in enumerate(scores):
        t = float(np.clip((s - lo_s) / max(hi_s - lo_s, 1e-9), 0, 1))
        h = 3 + t * (lane_h - 3)
        colour = (int(90 + 60 * (1 - t)), int(100 + 120 * t), 110)
        d.rectangle([16 + i * bar, y + lane_h - h, 16 + (i + 1) * bar - 1, y + lane_h], fill=colour)
    d.text((16, y + lane_h + 4), 'sharpness lane: the whole clip, relative to itself', fill=MUTED)
    y += lane_h + 30

    # The 15-bar strip for the window.
    d.rounded_rectangle([12, y, W - 12, y + 74], 10, fill=PANEL)
    wl, wh = window.min(), window.max()
    bw = (W - 48) / 15
    for k, s in enumerate(window):
        t = (s - wl) / max(wh - wl, 1e-9)
        h = 8 + t * 44
        x0 = 24 + k * bw
        colour = GREEN if lo + k == best else (110, 120, 132)
        d.rectangle([x0 + 2, y + 58 - h, x0 + bw - 2, y + 58], fill=colour)
        if lo + k == playhead:
            d.rectangle([x0, y + 58 - h - 3, x0 + bw, y + 60], outline=TEXT)
    d.text((24, y + 60), 'outlined: where you stopped    green: sharpest', fill=MUTED)
    y += 90

    # Buttons.
    d.rounded_rectangle([16, y, W / 2 - 6, y + 56], 12, fill=PANEL, outline=ACCENT)
    d.text((40, y + 21), 'Find sharpest', fill=TEXT)
    d.rounded_rectangle([W / 2 + 6, y, W - 16, y + 56], 12, fill=ACCENT)
    d.text((W / 2 + 30, y + 21), 'Grab this frame', fill=(255, 255, 255))
    y += 72
    d.text((16, y), 'Frames: Real-Blurred-Videos clip 006, MIT licence.', fill=MUTED)
    img.save(out)
    print(out, 'playhead', playhead + 1, 'best', best + 1, 'scores', round(scores[playhead], 1), round(scores[best], 1))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
