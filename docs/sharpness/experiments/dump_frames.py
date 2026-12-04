"""Write a few real frames as raw RGBA with metrics.py's blur value, for check_against_app.mjs."""
import glob
import json
import os
import sys

import numpy as np
from PIL import Image

import metrics as m

data, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
paths = sorted(glob.glob(os.path.join(data, 'BSD_2ms16ms/test/*/Blur/RGB/*.png')))[::150]
paths += sorted(glob.glob(os.path.join(data, 'Real-Blurred-Videos/*/*.png')))[::200]
index = []
for i, p in enumerate(paths):
    rgba = np.asarray(Image.open(p).convert('RGBA'))
    name = f'frame{i:02d}.rgba'
    rgba.tofile(os.path.join(out, name))
    index.append({'file': name, 'width': rgba.shape[1], 'height': rgba.shape[0],
                  'python': m.crete_blur(m.luma(rgba[..., :3]))})
with open(os.path.join(out, 'index.json'), 'w') as f:
    json.dump(index, f)
print(len(index), 'frames')
