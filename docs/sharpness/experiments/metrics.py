"""Sharpness metrics and helpers shared by the experiments.

`crete` reproduces `src/lib/sharpness.ts` exactly (same luma weights, same
3x3 median, same 9-tap box re-blur with edge repetition, same first-line
exclusion); `check_against_app.mjs` confirms the two agree. The other metrics
are the candidates it is compared with.
"""
import numpy as np
from PIL import Image
from scipy import ndimage


def luma(rgb):
    """BT.601 luma as the app computes it, float32."""
    rgb = rgb.astype(np.float32)
    return (rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114).astype(np.float32)


def load_luma(path):
    return luma(np.asarray(Image.open(path).convert('RGB')))


def fit_edge(width, height, max_edge):
    """`fitToMaxEdge` from src/lib/scale.ts: never upscales, rounds, at least 1px."""
    longest = max(width, height)
    if max_edge <= 0 or longest <= max_edge:
        return width, height
    s = max_edge / longest
    return max(1, round(width * s)), max(1, round(height * s))


def downscale(img, max_edge, method='bilinear'):
    """Shrink a float image so its longest edge is `max_edge`.

    'bilinear' samples four source pixels per output pixel with no
    pre-filter, the way a 2D canvas `drawImage` with default smoothing
    shrinks a video frame; at big factors it aliases. 'box' averages the
    whole footprint, the best case.
    """
    h, w = img.shape
    tw, th = fit_edge(w, h, max_edge)
    if (tw, th) == (w, h):
        return img
    if method == 'box':
        return np.asarray(Image.fromarray(img.astype(np.float32), 'F').resize((tw, th), Image.BOX), np.float32)
    ys = (np.arange(th) + 0.5) * (h / th) - 0.5
    xs = (np.arange(tw) + 0.5) * (w / tw) - 0.5
    yy, xx = np.meshgrid(ys, xs, indexing='ij')
    return ndimage.map_coordinates(img, [yy, xx], order=1, mode='nearest').astype(np.float32)


# ---------------------------------------------------------------------------
# Crété et al. 2007, as shipped
# ---------------------------------------------------------------------------

TAPS = 9


def _axis_sums(f, axis):
    """(sum dF, sum V) along `axis`, first line of the other axis excluded."""
    if axis == 0:
        f = f[:, 1:]
    else:
        f = f[1:, :]
    b = ndimage.uniform_filter1d(f.astype(np.float64), TAPS, axis=axis, mode='nearest')
    df = np.abs(np.diff(f.astype(np.float64), axis=axis))
    db = np.abs(np.diff(b, axis=axis))
    return df.sum(), np.maximum(0.0, df - db).sum()


def crete_blur(y, median=True):
    """Blur in [0, 1] (0 sharp); None when flat."""
    if y.min() == y.max() or min(y.shape) < 2:
        return None
    s = ndimage.median_filter(y, size=3, mode='nearest') if median else y
    out = []
    for axis in (0, 1):
        sf, sv = _axis_sums(s, axis)
        out.append(None if sf <= 0 else (sf - sv) / sf)
    if out[0] is None and out[1] is None:
        return None
    return max(v for v in out if v is not None)


def crete(y, median=True):
    """The app's 0-100 score, unrounded."""
    b = crete_blur(y, median)
    return None if b is None else (1 - b) * 100


def crete_axes(y, median=True):
    """Blur along each axis (vertical, horizontal) and the two diagonals."""
    s = ndimage.median_filter(y, size=3, mode='nearest') if median else y
    v = _axis_sums(s, 0)
    h = _axis_sums(s, 1)
    res = {'v': (v[0] - v[1]) / v[0], 'h': (h[0] - h[1]) / h[0]}
    # Diagonals: shear-free approximation by rotating 45 degrees is costly;
    # instead compare each pixel with its diagonal neighbour against a
    # diagonal box blur.
    for name, (dy, dx) in {'d1': (1, 1), 'd2': (1, -1)}.items():
        k = np.zeros((TAPS, TAPS))
        for i in range(TAPS):
            k[i, i if dx == 1 else TAPS - 1 - i] = 1.0 / TAPS
        b = ndimage.convolve(s.astype(np.float64), k, mode='nearest')
        sh = np.roll(np.roll(s, -dy, 0), -dx, 1).astype(np.float64)
        bh = np.roll(np.roll(b, -dy, 0), -dx, 1)
        df = np.abs(sh - s)[TAPS:-TAPS, TAPS:-TAPS]
        db = np.abs(bh - b)[TAPS:-TAPS, TAPS:-TAPS]
        sf = df.sum()
        res[name] = (sf - np.maximum(0, df - db).sum()) / sf
    return res


# ---------------------------------------------------------------------------
# Candidates
# ---------------------------------------------------------------------------

def lap_var(y, median=False):
    """Variance of the 3x3 Laplacian (Pech-Pacheco et al. 2000)."""
    s = ndimage.median_filter(y, size=3, mode='nearest') if median else y
    return float(ndimage.laplace(s.astype(np.float64), mode='nearest').var())


def tenengrad(y, median=False):
    """Mean squared Sobel gradient (Krotkov 1987)."""
    s = (ndimage.median_filter(y, size=3, mode='nearest') if median else y).astype(np.float64)
    gx = ndimage.sobel(s, 1, mode='nearest')
    gy = ndimage.sobel(s, 0, mode='nearest')
    return float((gx * gx + gy * gy).mean())


def tile_scores(y, tile, fn):
    """`fn` on each full tile, with the tile's own contrast (std)."""
    h, w = y.shape
    out = []
    for ty in range(0, h - tile + 1, tile):
        for tx in range(0, w - tile + 1, tile):
            t = y[ty:ty + tile, tx:tx + tile]
            out.append((fn(t), float(t.std())))
    return out


def crete_local(y, tile=64, share=0.1, min_std=4.0):
    """Mean Crété score of the sharpest `share` of tiles that have detail."""
    s = ndimage.median_filter(y, size=3, mode='nearest')
    scores = [v for v, sd in tile_scores(s, tile, lambda t: crete(t, median=False)) if v is not None and sd >= min_std]
    if not scores:
        return None
    scores.sort(reverse=True)
    n = max(1, int(round(len(scores) * share)))
    return float(np.mean(scores[:n]))


def grad_top(y, share=0.01, median=True):
    """Mean gradient magnitude of the strongest `share` of pixels: 'how crisp are the best edges'."""
    s = (ndimage.median_filter(y, size=3, mode='nearest') if median else y).astype(np.float64)
    gx = ndimage.sobel(s, 1, mode='nearest')
    gy = ndimage.sobel(s, 0, mode='nearest')
    g = np.sqrt(gx * gx + gy * gy).ravel()
    k = max(1, int(len(g) * share))
    return float(np.partition(g, -k)[-k:].mean())


def edge_width(y, median=True):
    """Crispness of the strongest edges: top-1% gradient over top-1% local contrast.

    A blurred step has the same contrast but a lower peak slope, so the ratio
    falls with blur and is less tied to how much texture the scene has.
    """
    s = (ndimage.median_filter(y, size=3, mode='nearest') if median else y).astype(np.float64)
    gx = ndimage.sobel(s, 1, mode='nearest') / 8
    gy = ndimage.sobel(s, 0, mode='nearest') / 8
    g = np.sqrt(gx * gx + gy * gy)
    contrast = ndimage.maximum_filter(s, 9) - ndimage.minimum_filter(s, 9)
    mask = contrast > np.percentile(contrast, 90)
    if not mask.any():
        return None
    return float(np.mean(g[mask] / np.maximum(contrast[mask], 1)))


def log_energy(y, sigma=1.0):
    """Squared Laplacian of Gaussian at `sigma` px, scale-normalised."""
    return (sigma * sigma * ndimage.gaussian_laplace(y.astype(np.float64), sigma)) ** 2


def log_sharpness(y, sigma=1.0):
    """Section 23's pick: log of the mean squared LoG response; None when flat."""
    e = float(log_energy(y, sigma).mean())
    return None if e <= 0 else float(np.log(e))


CANDIDATES = {
    'crete': lambda y: crete(y, True),
    'crete_raw': lambda y: crete(y, False),
    'crete_local': crete_local,
    'lapvar': lambda y: lap_var(y, False),
    'lapvar_med': lambda y: lap_var(y, True),
    'tenengrad': lambda y: tenengrad(y, False),
    'tenengrad_med': lambda y: tenengrad(y, True),
    'grad_top': grad_top,
    'edge_width': edge_width,
    'log_sharpness': log_sharpness,
}


# ---------------------------------------------------------------------------
# Ground truth from a sharp twin
# ---------------------------------------------------------------------------

def match_photometry(blur, sharp):
    """Fit sharp to blur's brightness (gain and offset) on low-passed copies, so blur doesn't bias the fit."""
    lb = ndimage.gaussian_filter(blur.astype(np.float64), 6)
    ls = ndimage.gaussian_filter(sharp.astype(np.float64), 6)
    a, b = np.polyfit(ls.ravel(), lb.ravel(), 1)
    return a * sharp + b


def ssim(x, y, sigma=1.5, L=255.0):
    x = x.astype(np.float64)
    y = y.astype(np.float64)
    c1, c2 = (0.01 * L) ** 2, (0.03 * L) ** 2
    g = lambda z: ndimage.gaussian_filter(z, sigma)
    mx, my = g(x), g(y)
    sxx = g(x * x) - mx * mx
    syy = g(y * y) - my * my
    sxy = g(x * y) - mx * my
    m = ((2 * mx * my + c1) * (2 * sxy + c2)) / ((mx * mx + my * my + c1) * (sxx + syy + c2))
    return float(m[8:-8, 8:-8].mean())


def psnr(x, y, L=255.0):
    mse = float(np.mean((x.astype(np.float64) - y.astype(np.float64)) ** 2))
    return 10 * np.log10(L * L / max(mse, 1e-12))
