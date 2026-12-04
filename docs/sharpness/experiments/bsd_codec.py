"""Does the window test survive phone-style compression? Do frame sizes in the file predict sharpness?

    python3 -I bsd_codec.py DATA_DIR WORK_DIR > results/bsd_codec.md

Each BSD blurred sequence is encoded the way a phone would, at a bitrate
scaled from a phone's 1080p30 rate by pixel count (H.264 ~16 Mbit/s and
HEVC ~8 Mbit/s at 1080p become 2.4 and 1.2 Mbit/s at 640x480), plus a
starved H.264 at 0.8 Mbit/s. The decoded frames are scored at 320 px.

The second question costs nothing to ask in the app: an MP4's sample table
lists every frame's size in bytes, readable without decoding anything. A
frame with less detail compresses smaller, so maybe the biggest frame in a
window is the sharpest. Keyframes are bigger for other reasons, so sizes are
compared within frame type.
"""
import glob
import json
import os
import subprocess
import sys

import numpy as np

import metrics as m

ENCODES = {
    'h264_2.4M': ['-c:v', 'libx264', '-preset', 'medium', '-b:v', '2400k', '-g', '30', '-bf', '0'],
    'h264_2.4M_bf': ['-c:v', 'libx264', '-preset', 'medium', '-b:v', '2400k', '-g', '60', '-bf', '2'],
    'hevc_1.2M': ['-c:v', 'libx265', '-preset', 'fast', '-b:v', '1200k', '-x265-params', 'log-level=error:keyint=30', '-tag:v', 'hvc1'],
    'h264_0.8M': ['-c:v', 'libx264', '-preset', 'medium', '-b:v', '800k', '-g', '30', '-bf', '0'],
}
K = 7


def encode(seq_dir, out, args):
    if not os.path.exists(out):
        subprocess.run(
            ['ffmpeg', '-loglevel', 'error', '-y', '-framerate', '30', '-i', os.path.join(seq_dir, 'Blur/RGB/%08d.png'),
             '-pix_fmt', 'yuv420p', *args, out],
            check=True,
        )


def decode_luma(path, w=640, h=480):
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', path, '-f', 'rawvideo', '-pix_fmt', 'gray', '-'],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)


def packet_sizes(path):
    """Size in bytes and keyframe flag of each frame, in presentation order."""
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'packet=pts,size,flags', '-of', 'json', path], check=True, capture_output=True).stdout
    pkts = sorted(json.loads(out)['packets'], key=lambda p: int(p['pts']))
    return np.array([int(p['size']) for p in pkts], float), np.array(['K' in p['flags'] for p in pkts])


def window_removed(gt, score):
    short, rand, hits = [], [], []
    for c in range(K, len(gt) - K):
        g, s = gt[c - K:c + K + 1], score[c - K:c + K + 1]
        best = g.max()
        pick = int(np.nanargmax(s))
        short.append(best - g[pick])
        rand.append(best - g.mean())
        hits.append(best - g[pick] <= 0.01)
    return short, rand, hits


def main(data, work):
    os.makedirs(work, exist_ok=True)
    acc = {name: ([], [], []) for name in ['png', *ENCODES, 'size_h264', 'size_hevc']}
    for seq_dir in sorted(glob.glob(os.path.join(data, 'BSD_2ms16ms/test/*'))):
        seq = os.path.basename(seq_dir)
        paths = sorted(glob.glob(os.path.join(seq_dir, 'Blur/RGB/*.png')))
        gt, png_scores = [], []
        for p in paths:
            y = m.load_luma(p)
            gt.append(m.ssim(y, m.match_photometry(y, m.load_luma(p.replace('/Blur/', '/Sharp/')))))
            png_scores.append(m.crete(m.downscale(y, 320)))
        gt = np.array(gt)
        for i, v in enumerate(window_removed(gt, np.array(png_scores))):
            acc['png'][i].extend(v)
        for name, args in ENCODES.items():
            out = os.path.join(work, f'{seq}_{name}.mp4')
            encode(seq_dir, out, args)
            frames = decode_luma(out)[: len(gt)]
            scores = np.array([m.crete(m.downscale(f, 320)) for f in frames])
            for i, v in enumerate(window_removed(gt, scores)):
                acc[name][i].extend(v)
            if name in ('h264_2.4M', 'hevc_1.2M'):
                sizes, key = packet_sizes(out)
                sizes = sizes[: len(gt)]
                key = key[: len(gt)]
                # Keyframes are never preferred by size alone: rank within type.
                z = sizes.copy()
                for flag in (True, False):
                    sel = key == flag
                    if sel.sum() > 1:
                        z[sel] = (sizes[sel] - sizes[sel].mean()) / (sizes[sel].std() + 1e-9)
                tag = 'size_h264' if name.startswith('h264') else 'size_hevc'
                for i, v in enumerate(window_removed(gt, z)):
                    acc[tag][i].extend(v)
        print(f'<!-- {seq} done -->', flush=True)

    print('# Compression, and frame sizes as a free hint\n')
    print(f'BSD 2ms/16ms test split, +/-{K} frame windows, Crété scored at 320 px. Produced by `bsd_codec.py`.\n')
    print('| frames scored | random pick\'s shortfall removed | pick within 0.01 SSIM of best |')
    print('|---|---|---|')
    labels = {
        'png': 'lossless (PNG)',
        'h264_2.4M': 'H.264, phone-like rate, GOP 30',
        'h264_2.4M_bf': 'H.264, phone-like rate, GOP 60 with B-frames',
        'hevc_1.2M': 'HEVC, phone-like rate',
        'h264_0.8M': 'H.264, starved (a third of the rate)',
        'size_h264': 'no decoding: biggest frame (H.264 sizes)',
        'size_hevc': 'no decoding: biggest frame (HEVC sizes)',
    }
    for name, label in labels.items():
        short, rand, hits = acc[name]
        print(f'| {label} | {1 - np.mean(short) / np.mean(rand):.0%} | {np.mean(hits):.0%} |')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
