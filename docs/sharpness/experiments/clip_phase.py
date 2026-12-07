"""Compression against blur on the same frames: how big is each effect on a measure?

    python3 clip_phase.py CLIP.mp4 WORK_DIR

Encodes the clip's frames three times with clip_synth.py's settings:

- A: as they are;
- B: starting one frame later. All three use a fixed pattern of three
  B-frames between P-frames (x264 picks P-frames by content otherwise, and
  a one-frame shift then changes nothing), so the shift puts half the
  frames in a P-frame in one file and a B-frame in the other, with
  identical content;
- C: as A, with 1 px of straight motion blur in a random direction on every
  frame (so C's frame types mostly match A's).

Writes WORK_DIR/phase.npz: for each source frame, its decoded copy from A,
B and C and the frame types, so a measure's compression effect (A against B
where the types differ) and its blur effect (A against C where the types
match) can be set side by side on the same pictures.
"""
import os
import sys

import numpy as np

from clip_synth import SEED, blur, decode, encode, frame_types, probe

FIXED_GOP = ('-x264-params', 'b-adapt=0:bframes=3:scenecut=0')


def main(clip, work):
    os.makedirs(work, exist_ok=True)
    width, height, rate = probe(clip)
    src = decode(clip, width, height)
    rng = np.random.default_rng(SEED + 1)
    angles = rng.uniform(0, np.pi, len(src))
    soft = np.stack([blur(f, 1, a) for f, a in zip(src, angles)])
    out = {}
    for name, frames in (('a', src), ('b', src[1:]), ('c', soft)):
        path = os.path.join(work, f'phase_{name}.mp4')
        encode(frames, rate, path, FIXED_GOP)
        out[name] = decode(path, width, height)
        out[f'{name}_types'] = frame_types(path)
    # Align B to the source's numbering: B's frame k is source frame k + 1.
    out['b'] = np.concatenate([out['a'][:1], out['b']])
    out['b_types'] = np.concatenate([['-'], out['b_types']])
    np.savez(os.path.join(work, 'phase.npz'), **out)
    ta, tb = out['a_types'], out['b_types']
    print('frames P in one file and B in the other:', int(np.sum((ta == 'P') & (tb == 'B')) + np.sum((ta == 'B') & (tb == 'P'))))
    print('frames whose type matches between A and C:', int(np.sum(ta == out['c_types'])))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
