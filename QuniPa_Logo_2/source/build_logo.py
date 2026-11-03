#!/usr/bin/env python3
"""
QuniPa logo v2 – build script.
Rebuilds every deliverable (SVG, PDF, EPS, PNG, CMYK print files) from the supplied artwork via qgeom.py.
Run:  python3 build_logo.py            (writes ../logos and ../QuniPa_MASTER_horizontal_color.svg)
"""
import os, math, shutil, ctypes.util

# macOS: the system Python cannot see Homebrew's lib folder, so help cairocffi find libcairo there
_find_library = ctypes.util.find_library
ctypes.util.find_library = lambda n: _find_library(n) or next(
    (p for p in (f'/opt/homebrew/lib/lib{n}.dylib', f'/usr/local/lib/lib{n}.dylib') if os.path.exists(p)), None)

import cairosvg
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
from reportlab.pdfgen import canvas as rl_canvas
from qgeom import *

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)                       # the package folder
ARTWORK = os.path.join(HERE, 'artwork', 'QuniPa_supplied_horizontal.svg')
FONT_MED = os.path.join(HERE, 'fonts', 'IBMPlexSans-Medium.ttf')

# --------------------------------------------------------------------------
# Palette  (derived values: see derive_colours.py)
# --------------------------------------------------------------------------
BRAND = {
    'sage':    dict(name='QuniPa Sage', hex='#6F756C', cmyk=(55, 40, 50, 25)),
    'ink':     dict(name='QuniPa Ink',  hex='#2C2C2C', cmyk=(75, 70, 65, 65)),
    'sage_d':  dict(name='Sage (on dark)',  hex='#A7ADA3'),
    'paper_d': dict(name='Paper (on dark)', hex='#F2F3F0'),
    'night':   dict(name='Night (dark background)', hex='#161916'),
    # classic palette: the colours of the first QuniPa logo, in the Sage and Ink roles
    'orange':   dict(name='Classic Orange', hex='#D45500', cmyk=(0, 75, 95, 15)),
    'navy':     dict(name='Classic Navy',   hex='#1D3A8C', cmyk=(95, 80, 0, 10)),
    'orange_d': dict(name='Orange (on dark)', hex='#FC793A'),
    'navy_d':   dict(name='Navy (on dark)',   hex='#9FBDFF'),
}

# variant -> role colours (hex) ; CMYK overrides for print
VARIANTS = {
    'color':          dict(sage='#6F756C', ink='#2C2C2C', bg='#FFFFFF',
                           cmyk=dict(sage=(55, 40, 50, 25), ink=(75, 70, 65, 65))),
    'color-on-dark':  dict(sage='#A7ADA3', ink='#F2F3F0', bg='#161916', cmyk=None),
    'gray':           dict(sage='#737373', ink='#2C2C2C', bg='#FFFFFF',
                           cmyk=dict(sage=(0, 0, 0, 70), ink=(0, 0, 0, 95))),
    'gray-on-dark':   dict(sage='#ABABAB', ink='#F2F2F2', bg='#161916', cmyk=None),
    'black':          dict(sage='#000000', ink='#000000', bg='#FFFFFF',
                           cmyk=dict(sage=(0, 0, 0, 100), ink=(0, 0, 0, 100))),
    'white':          dict(sage='#FFFFFF', ink='#FFFFFF', bg='#161916', cmyk=None),
    'classic':        dict(sage='#D45500', ink='#1D3A8C', bg='#FFFFFF',
                           cmyk=dict(sage=(0, 75, 95, 15), ink=(95, 80, 0, 10))),
    'classic-on-dark': dict(sage='#FC793A', ink='#9FBDFF', bg='#161916', cmyk=None),
}
ROLES = ('sage', 'ink')

# --------------------------------------------------------------------------
# Typeface outlines (secondary typeface, descriptor only)
# --------------------------------------------------------------------------
class OutlinePen(BasePen):
    def __init__(self, gs, scale, dx, dy):
        super().__init__(gs); self.p = Path(); self.s = scale; self.dx = dx; self.dy = dy
    def _t(self, pt): return (pt[0] * self.s + self.dx, -pt[1] * self.s + self.dy)
    def _moveTo(self, pt): self.p.M(*self._t(pt))
    def _lineTo(self, pt): self.p.L(*self._t(pt))
    def _curveToOne(self, a, b, c): self.p.C(*self._t(a), *self._t(b), *self._t(c))
    def _closePath(self): self.p.Z()


def text_path(text, font_path, cap_height_units, width_units=None, tracking_em=0.16, x0=0.0, baseline=0.0):
    f = TTFont(font_path); gs = f.getGlyphSet(); cmap = f.getBestCmap(); upm = f['head'].unitsPerEm
    cap = f['OS/2'].sCapHeight
    size = cap_height_units / (cap / upm)       # font size in units
    k = size / upm
    names = [cmap[ord(c)] for c in text]
    adv = [f['hmtx'][n][0] * k for n in names]
    if width_units is not None:
        nat = sum(adv)
        # sidebearing compensation so the ink (not the advance box) spans exactly width_units
        lsb0 = f['hmtx'][names[0]][1] * k
        gl = f['glyf'][names[-1]]
        rsb_last = (f['hmtx'][names[-1]][0] - (gl.xMax)) * k
        tr = (width_units - nat + lsb0 + rsb_last) / (len(text) - 1)
        x = x0 - lsb0
    else:
        tr = tracking_em * size; x = x0
    out = Path()
    for n, a in zip(names, adv):
        pen = OutlinePen(gs, k, x, baseline)
        gs[n].draw(pen)
        out.extend(pen.p)
        x += a + tr
    return out, tr / size


# --------------------------------------------------------------------------
# Parts, as supplied (artwork units, the positions of the supplied horizontal lockup)
# --------------------------------------------------------------------------
ART = load_artwork(ARTWORK)
COMPACT = dict(weight=1.4, hole=1.1)     # compact emblem: strokes x1.4, node openings x1.1

def build_emblem():
    return ART['orbits'] + ART['monogram']

def build_compact_emblem():
    """Emblem for small sizes: same drawing, heavier orbit strokes, slightly wider node openings."""
    return load_artwork(ARTWORK, **COMPACT)['orbits'] + ART['monogram']

def build_monogram():
    return list(ART['monogram'])

def build_wordmark():
    return list(ART['wordmark'])

# x-height band of u n i a (top, baseline), used for alignment and clear space
XH_TOP, XH_BASE = bbox_of([it for it in ART['wordmark'] if it[0] == 'letter-u'])[1::2]
GEOM = ART['construction']       # orbit circles, node outer diameters, stroke (artwork units)


# --------------------------------------------------------------------------
# Lockups
# --------------------------------------------------------------------------
def place(items, sx, dx, dy):
    return transform_items(items, compose(S(sx), T(dx, dy)))


def lay_horizontal(descriptor=None):
    """The supplied lockup; with a descriptor, the wordmark + descriptor block is centred on the emblem."""
    em = build_emblem(); wm = build_wordmark()
    if not descriptor:
        return em + wm
    wbb = bbox_of(wm)
    cap = 30.0
    base = wbb[3] + 24.0 + cap
    dp, tr = text_path(descriptor, FONT_MED, cap, width_units=wbb[2] - wbb[0], x0=wbb[0], baseline=base)
    lay_horizontal.tracking = tr
    block = wm + [('descriptor', dp, 'ink')]
    ebb = bbox_of(em); bb = bbox_of(block)
    return em + place(block, 1.0, 0.0, (ebb[1] + ebb[3]) / 2.0 - (bb[1] + bb[3]) / 2.0)


def lay_stacked(wm_scale=0.62, gap=36.0):
    em = build_emblem(); wm = build_wordmark()
    ebb = bbox_of(em); wbb = bbox_of(wm)
    wx = (ebb[0] + ebb[2]) / 2.0 - (wbb[0] + wbb[2]) / 2.0 * wm_scale
    wy = ebb[3] + gap - wbb[1] * wm_scale
    return em + place(wm, wm_scale, wx, wy)


LAYOUTS = {
    'horizontal':            lambda: lay_horizontal(),
    'horizontal-descriptor': lambda: lay_horizontal('RESEARCH GROUP'),
    'stacked':               lambda: lay_stacked(),
    'emblem':                lambda: build_emblem(),
    'emblem-compact':        lambda: build_compact_emblem(),
    'monogram':              lambda: build_monogram(),
    'wordmark':              lambda: build_wordmark(),
}
PNG_LONG_SIDE = {'horizontal': 4000, 'horizontal-descriptor': 4000, 'stacked': 3000, 'emblem': 3000,
                 'emblem-compact': 3000, 'monogram': 3000, 'wordmark': 4000}
MARGIN = 0.005   # hairline safety margin (fraction of longest side) – NOT the clear space


def finish_offset(items):
    """The translation finish() applies (artwork units -> layout units)."""
    x0, y0, x1, y1 = bbox_of(items)
    mg = MARGIN * max(x1 - x0, y1 - y0)
    return -x0 + mg, -y0 + mg


def finish(items):
    """Normalise to origin with a hairline margin; returns items, (w,h)."""
    x0, y0, x1, y1 = bbox_of(items)
    dx, dy = finish_offset(items)
    return transform_items(items, T(dx, dy)), (x1 - x0 + 2 * (dx + x0), y1 - y0 + 2 * (dy + y0))


# --------------------------------------------------------------------------
# Writers
# --------------------------------------------------------------------------
def svg_string(items, size, palette, title, desc):
    w, h = size
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.3f} {h:.3f}" width="{w:.3f}" height="{h:.3f}" role="img" aria-labelledby="t d">',
           f'<title id="t">{title}</title><desc id="d">{desc}</desc>']
    for name, p, role in items:
        out.append(f'<path id="{name}" fill="{palette[role]}" fill-rule="evenodd" d="{p.d()}"/>')
    out.append('</svg>')
    return '\n'.join(out)


def _rgb(hexs):
    return tuple(int(hexs[i:i + 2], 16) / 255.0 for i in (1, 3, 5))


def pdf_write(path, items, size, palette, cmyk=None, scale=None, title=''):
    w, h = size
    k = scale or (400.0 / max(w, h))
    c = rl_canvas.Canvas(path, pagesize=(w * k, h * k), pageCompression=1)
    c.setTitle(title); c.setAuthor('QuniPa research group'); c.setSubject('Logo')
    for name, p, role in items:
        pa = c.beginPath()
        for s in p.segs:
            if s[0] == 'M': pa.moveTo(s[1] * k, (h - s[2]) * k)
            elif s[0] == 'L': pa.lineTo(s[1] * k, (h - s[2]) * k)
            elif s[0] == 'C': pa.curveTo(s[1] * k, (h - s[2]) * k, s[3] * k, (h - s[4]) * k, s[5] * k, (h - s[6]) * k)
            else: pa.close()
        if cmyk:
            cc = cmyk[role]; c.setFillColorCMYK(*[v / 100.0 for v in cc])
        else:
            c.setFillColorRGB(*_rgb(palette[role]))
        c.drawPath(pa, stroke=0, fill=1, fillMode=0)   # 0 = even-odd
    c.showPage(); c.save()


def eps_write(path, items, size, palette, cmyk=None, title=''):
    w, h = size
    k = 400.0 / max(w, h)
    W, H = w * k, h * k
    o = ['%!PS-Adobe-3.0 EPSF-3.0', f'%%Title: {title}', '%%Creator: QuniPa logo build script',
         f'%%BoundingBox: 0 0 {int(math.ceil(W))} {int(math.ceil(H))}',
         f'%%HiResBoundingBox: 0 0 {W:.4f} {H:.4f}',
         '%%LanguageLevel: 2', '%%Pages: 1', '%%EndComments', '%%Page: 1 1', 'gsave']
    f = lambda v: f'{v:.4f}'.rstrip('0').rstrip('.')
    for name, p, role in items:
        o.append(f'% {name}')
        if cmyk:
            o.append(' '.join(f(v / 100.0) for v in cmyk[role]) + ' setcmykcolor')
        else:
            o.append(' '.join(f(v) for v in _rgb(palette[role])) + ' setrgbcolor')
        o.append('newpath')
        for s in p.segs:
            if s[0] == 'M': o.append(f'{f(s[1]*k)} {f((h-s[2])*k)} moveto')
            elif s[0] == 'L': o.append(f'{f(s[1]*k)} {f((h-s[2])*k)} lineto')
            elif s[0] == 'C': o.append(f'{f(s[1]*k)} {f((h-s[2])*k)} {f(s[3]*k)} {f((h-s[4])*k)} {f(s[5]*k)} {f((h-s[6])*k)} curveto')
            else: o.append('closepath')
        o.append('eofill')
    o += ['grestore', 'showpage', '%%EOF']
    open(path, 'w', newline='\n').write('\n'.join(o) + '\n')


# --------------------------------------------------------------------------
def build_all():
    root = os.path.join(OUT, 'logos')
    if os.path.exists(root): shutil.rmtree(root)
    manifest = []
    for layout, fn in LAYOUTS.items():
        items, size = finish(fn())
        for var, V in VARIANTS.items():
            pal = {r: V[r] for r in ROLES}
            base = f'qunipa_{layout}_{var}'
            d_vec = os.path.join(root, layout, 'vector'); d_png = os.path.join(root, layout, 'png')
            os.makedirs(d_vec, exist_ok=True); os.makedirs(d_png, exist_ok=True)
            title = f'QuniPa logo – {layout} – {var}'
            svg = svg_string(items, size, pal, 'QuniPa', f'QuniPa research group logo ({layout}, {var})')
            sp = os.path.join(d_vec, base + '.svg'); open(sp, 'w').write(svg)
            pdf_write(os.path.join(d_vec, base + '.pdf'), items, size, pal, title=title)
            eps_write(os.path.join(d_vec, base + '.eps'), items, size, pal, title=title)
            long = PNG_LONG_SIDE[layout]
            kw = dict(output_width=long) if size[0] >= size[1] else dict(output_height=long)
            cairosvg.svg2png(url=sp, write_to=os.path.join(d_png, base + '.png'), **kw)
            # CMYK print files
            if V['cmyk']:
                d_cmyk = os.path.join(root, layout, 'print-cmyk'); os.makedirs(d_cmyk, exist_ok=True)
                pdf_write(os.path.join(d_cmyk, base + '_CMYK.pdf'), items, size, pal, cmyk=V['cmyk'], title=title + ' (CMYK)')
                eps_write(os.path.join(d_cmyk, base + '_CMYK.eps'), items, size, pal, cmyk=V['cmyk'], title=title + ' (CMYK)')
            if (layout, var) == ('horizontal', 'color'):
                shutil.copyfile(sp, os.path.join(OUT, 'QuniPa_MASTER_horizontal_color.svg'))
            manifest.append((layout, var, size))
    return manifest


if __name__ == '__main__':
    mf = build_all()
    print(len(mf), 'layout/variant combinations written to', os.path.join(OUT, 'logos'))
