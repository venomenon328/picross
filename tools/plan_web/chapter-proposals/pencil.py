"""Small coloured-pencil renderer: flat shapes with directional pigment, relief shading and graphite contours."""
import math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
N = 896
rng = np.random.default_rng(7)
random.seed(7)
def _streaks(angle, fine=1.0):
    big = int(N * 1.5)
    a = rng.normal(size=(int(big / (2.2 * fine)), int(big / 60)))
    im = Image.fromarray(a.astype('float32')).resize((big, big), Image.BICUBIC).rotate(angle, Image.BICUBIC)
    o = (big - N) // 2
    x = np.asarray(im)[o:o + N, o:o + N]
    return x / x.std()
_cache = {}
def streaks(angle):
    k = round(angle / 15) * 15
    if k not in _cache: _cache[k] = _streaks(k)
    return _cache[k]
grain = np.asarray(Image.fromarray(rng.normal(size=(N // 2, N // 2)).astype('float32')).resize((N, N), Image.BICUBIC))
def smooth(points, closed=True, steps=10):
    """Catmull-Rom through the given points."""
    p = [np.array(q, float) for q in points]; n = len(p); out = []
    for i in range(n if closed else n - 1):
        g = (lambda k: p[k % n]) if closed else (lambda k: p[min(max(k, 0), n - 1)])
        a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2)
        for s in range(steps):
            t = s / steps
            out.append(tuple(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    if not closed: out.append(tuple(p[-1]))
    return out
def ellipse(cx, cy, rx, ry, rot=0, a0=0, a1=360, n=72):
    r = math.radians(rot); out = []
    for i in range(n + (a1 - a0 < 360)):
        t = math.radians(a0 + (a1 - a0) * i / n); x, y = rx * math.cos(t), ry * math.sin(t)
        out.append((cx + x * math.cos(r) - y * math.sin(r), cy + x * math.sin(r) + y * math.cos(r)))
    return out
class Art:
    """Coordinates 0..100 on both axes."""
    def __init__(self):
        self.rgb = np.zeros((N, N, 3)); self.a = np.zeros((N, N)); self.k = N / 100
    def mask(self, polys, blur=.8):
        im = Image.new('L', (N, N)); d = ImageDraw.Draw(im)
        for p in polys: d.polygon([(x * self.k, y * self.k) for x, y in p], fill=255)
        return np.asarray(im.filter(ImageFilter.GaussianBlur(blur)), float) / 255
    def _over(self, color, m, box=None):
        x0, y0, x1, y1 = box or (0, 0, N, N)
        rgb, a = self.rgb[y0:y1, x0:x1], self.a[y0:y1, x0:x1]
        out = m + a * (1 - m)
        rgb[:] = np.where(out[..., None] > 1e-6, (color * m[..., None] + rgb * (a * (1 - m))[..., None]) / np.maximum(out, 1e-6)[..., None], 0)
        a[:] = out
    def fill(self, pts, color, angle=55, relief=3.0, depth=.30, tex=.075, line=.42, light=(-.7, -.7), clip=None, ink=(52, 44, 42), grad=None, jitter=.06):
        polys = pts if isinstance(pts[0][0], (list, tuple)) else [pts]
        allp = np.array([q for p in polys for q in p]) * self.k; pad = relief * self.k * 3 + 6
        x0, y0 = (int(max(0, v)) for v in allp.min(0) - pad); x1, y1 = (int(min(N, v)) for v in allp.max(0) + pad)
        im = Image.new('L', (x1 - x0, y1 - y0)); d = ImageDraw.Draw(im)
        for p in polys: d.polygon([(x * self.k - x0, y * self.k - y0) for x, y in p], fill=255)
        cut = np.asarray(im.filter(ImageFilter.GaussianBlur(.7)), float) / 255
        if clip is not None: cut = cut * clip[y0:y1, x0:x1]
        soft = np.asarray(Image.fromarray((cut * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(relief * self.k)), float) / 255
        s = int(relief * self.k * .8)
        rim = np.roll(soft, (int(light[1] * s), int(light[0] * s)), (0, 1)) - np.roll(soft, (-int(light[1] * s), -int(light[0] * s)), (0, 1))
        shade = 1 + depth * np.clip(rim, -1, 1) * 1.1 - depth * .45 * (1 - soft)
        def pig(a):
            t = streaks(a); oy, ox = (random.randrange(max(1, N - n + 1)) for n in cut.shape); return t[oy:oy + cut.shape[0], ox:ox + cut.shape[1]]
        dark = np.clip(pig(angle), -2.2, 2.2) * tex + np.clip(pig(angle + 45), -2, 2) * tex * .35 + grain[y0:y1, x0:x1] * .025
        v = np.array(color, float)[None, None, :] * (shade * (1 - np.maximum(dark, 0) * 1.4))[..., None]
        paper = np.clip(-dark, 0, .4)[..., None] * 1.5
        v = v * (1 - paper) + np.array([250, 244, 232]) * paper
        hi = np.clip(shade - 1, 0, 1)[..., None] * 1.1
        self._over(np.clip(v * (1 - hi) + 252 * hi, 0, 255), cut, (x0, y0, x1, y1))
        m = np.zeros((N, N)); m[y0:y1, x0:x1] = cut
        if line:
            for p in polys: self.stroke(list(p) + [p[0]], line, ink, clip=clip, jitter=jitter)
        return m
    def stroke(self, pts, w=.42, color=(52, 44, 42), alpha=.88, clip=None, jitter=.06, taper=False):
        """Graphite line: resampled, slightly wandering and changing in weight."""
        p = np.array(pts, float); seg = np.hypot(*np.diff(p, axis=0).T); L = np.concatenate([[0], np.cumsum(seg)])
        if L[-1] == 0: return
        n = max(2, int(L[-1] / .25)); t = np.linspace(0, L[-1], n)
        x, y = np.interp(t, L, p[:, 0]), np.interp(t, L, p[:, 1])
        def wander(scale, amp):
            q = rng.normal(size=max(3, int(L[-1] / scale) + 3)); return np.interp(np.linspace(0, len(q) - 1, n), range(len(q)), q) * amp
        x, y = x + wander(4, jitter), y + wander(4, jitter); ws = w * (1 + wander(3, .22))
        if taper: ws = ws * np.clip(np.sin(np.linspace(0, math.pi, n)) * 1.6, .25, 1)
        pad = w * self.k + 6
        x0, y0 = (int(max(0, v.min() * self.k - pad)) for v in (x, y)); x1, y1 = (int(min(N, v.max() * self.k + pad)) for v in (x, y))
        if x1 <= x0 or y1 <= y0: return
        im = Image.new('L', (x1 - x0, y1 - y0)); d = ImageDraw.Draw(im)
        for a, b, r in zip(x * self.k - x0, y * self.k - y0, np.maximum(ws, .1) / 2 * self.k): d.ellipse([a - r, b - r, a + r, b + r], fill=255)
        m = np.asarray(im.filter(ImageFilter.GaussianBlur(.7)), float) / 255 * np.clip(alpha + grain[y0:y1, x0:x1] * .1, 0, 1)
        if clip is not None: m = m * clip[y0:y1, x0:x1]
        self._over(np.array(color, float), m, (x0, y0, x1, y1))
    def hatch(self, clip, angle, gap=1.3, w=.2, color=(52, 44, 42), alpha=.35):
        r = math.radians(angle); dx, dy = math.cos(r), math.sin(r)
        im = Image.new('L', (N, N)); d = ImageDraw.Draw(im)
        for i in np.arange(-75, 75, gap):
            j = i + rng.normal() * gap * .18; cx, cy = 50 - dy * j, 50 + dx * j; q = rng.normal() * .4
            d.line([((cx - dx * 75) * self.k, (cy - dy * 75 + q) * self.k), ((cx + dx * 75) * self.k, (cy + dy * 75 - q) * self.k)], fill=255, width=max(1, round(w * self.k)))
        m = np.asarray(im.filter(ImageFilter.GaussianBlur(.7)), float) / 255 * np.clip(alpha + grain * .1, 0, 1) * clip
        self._over(np.array(color, float), m)
    def shadow(self, pts, alpha=.3, blur=1.0, color=(45, 34, 38), clip=None):
        im = Image.fromarray((self.mask([pts]) * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(blur * self.k))
        m = np.asarray(im, float) / 255 * alpha * (self.a if clip is None else clip)
        self._over(np.array(color, float), np.minimum(m, self.a))
    def save(self, path, size=256, pad=18):
        img = Image.fromarray(np.dstack([self.rgb, self.a * 255]).round().clip(0, 255).astype('uint8'), 'RGBA')
        box = img.getchannel('A').point(lambda v: 255 * (v > 24)).getbbox(); img = img.crop(box)
        side = size - 2 * pad; f = side / max(img.size); w, h = (max(1, round(v * f)) for v in img.size)
        img = img.convert('RGBa').resize((w, h), Image.LANCZOS).convert('RGBA')
        out = Image.new('RGBA', (size, size)); out.paste(img, ((size - w) // 2, (size - h) // 2)); out.save(path, optimize=True)
