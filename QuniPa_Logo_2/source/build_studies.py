#!/usr/bin/env python3
"""
QuniPa logo v2 – colour studies.
One sheet with the logo in the supplied and classic colours and in six exploratory palettes (the pairs tried on
the first QuniPa logo): stacked, horizontal, with descriptor, outline, app-icon tiles, on solid colour.
A playground, not part of the identity: nothing here is in the guidelines.
Run:  python3 build_studies.py            (writes ../colour-studies)
"""
import os, math, shutil
from build_logo import *
from build_logo import _rgb
from derive_colours import to_oklch, with_L

FONT_REG = os.path.join(HERE, 'fonts', 'IBMPlexSans-Regular.ttf')
DIR = os.path.join(OUT, 'colour-studies')
DESCRIPTOR = 'Palermo quantum theory group'
NEUTRAL = BRAND['ink']['hex']            # neutral wordmark
PAPER, NIGHT = BRAND['paper_d']['hex'], BRAND['night']['hex']
CAPTION, CAPTION_DARK = '#6A6F67', '#2C2C2C'
OUTLINE_W = 1.1                          # outline studies: stroke width (sheet units)

# exploratory palettes: name, Ink role, Sage role (sampled from the colour studies of the first logo)
PALETTES = [
    ('Navy / Green',   '#273987', '#457527'),
    ('Wine / Orange',  '#75150F', '#ED6F2D'),
    ('Violet / Teal',  '#572D99', '#3987A5'),
    ('Black / Rust',   '#1B1B1B', '#C35D27'),
    ('Indigo / Gold',  '#2D037B', '#CFAB39'),
    ('Slate / Green',  '#2D2D39', '#457527'),
]

def on_dark(h, L):
    """Same hue, at least OKLCH lightness L; near-neutral colours become Paper."""
    l, c, _ = to_oklch(h)
    return PAPER if c < 0.03 else with_L(h, max(l, L))

def dark_pair(ink, sage):
    return on_dark(ink, 0.80), on_dark(sage, 0.72)

# logo on solid colour: name, background, Ink role, Sage role
BANNERS = [
    ('Green',         '#5DAB33', '#273987', '#FFFFFF'),
    ('Slate',         '#2D2D39', PAPER,     on_dark('#457527', 0.72)),
    ('Rust',          '#C35D27', '#FFFFFF', '#1B1B1B'),
    ('Night',         NIGHT,     PAPER,     '#ED6F2D'),
    ('Classic navy',  '#1D3A8C', '#FFFFFF', VARIANTS['classic-on-dark']['sage']),
    ('Indigo',        '#2D037B', '#FFFFFF', '#CFAB39'),
]


# --------------------------------------------------------------------------
# Lockups and drawing helpers  (a display entry is (path, fill, stroke, stroke width))
# --------------------------------------------------------------------------
def lay_descriptor():
    """Horizontal lockup with a sentence-case descriptor spanning u…a, below the descenders;
    the wordmark + descriptor block is centred on the emblem."""
    em, wm = build_emblem(), build_wordmark()
    u0 = bbox_of([it for it in wm if it[0] == 'letter-u'])[0]
    a1 = bbox_of([it for it in wm if it[0] == 'letter-a'])[2]
    p, _ = text_path(DESCRIPTOR, FONT_REG, 1.0, tracking_em=0.02)
    x0, _, x1, _ = p.bbox()
    cap = (a1 - u0) / (x1 - x0)
    p, _ = text_path(DESCRIPTOR, FONT_REG, cap, tracking_em=0.02, baseline=bbox_of(wm)[3] + 22.0 + cap)
    block = wm + [('descriptor', p.tf(T(u0 - p.bbox()[0], 0)), 'ink')]
    ebb, bb = bbox_of(em), bbox_of(block)
    return em + place(block, 1.0, 0.0, (ebb[1] + ebb[3]) / 2.0 - (bb[1] + bb[3]) / 2.0)

LAYOUTS['horizontal-palermo'] = lay_descriptor


def put(layout, x, y, w=None, h=None, anchor='start'):
    """Scale a layout to width w (or height h) with its top-left at (x, y); anchor='middle' centres it on x."""
    items, (iw, ih) = finish(LAYOUTS[layout]())
    k = w / iw if w else h / ih
    if anchor == 'middle': x -= iw * k / 2
    return transform_items(items, compose(S(k), T(x, y))), iw * k, ih * k

def paint(items, ink, sage, word=None, outline=False):
    """Entries in the given role colours; `word` recolours all six letters of the wordmark.
    Outline keeps the descriptor filled (too small to read as outlines)."""
    out = []
    for name, p, role in items:
        c = word if word and name.startswith('letter-') else (ink if role == 'ink' else sage)
        out.append((p, None, c, OUTLINE_W) if outline and name != 'descriptor' else (p, c, None, 0))
    return out

def logo(layout, x, y, ink, sage, w=None, h=None, anchor='start', **kw):
    items, _, _ = put(layout, x, y, w, h, anchor)
    return paint(items, ink, sage, **kw)

def rrect(x, y, w, h, r):
    p = Path().M(x + r, y).L(x + w - r, y)
    p.arc(x + w - r, y + r, r, -math.pi / 2, 0).L(x + w, y + h - r)
    p.arc(x + w - r, y + h - r, r, 0, math.pi / 2).L(x + r, y + h)
    p.arc(x + r, y + h - r, r, math.pi / 2, math.pi).L(x, y + r)
    return p.arc(x + r, y + r, r, math.pi, 1.5 * math.pi).Z()

def tile(x, y, size, layout, ink, sage, bg, border=None, pad=0.15, r=None):
    """A rounded square (app icon) with the layout centred in it."""
    items, (iw, ih) = finish(LAYOUTS[layout]())
    k = size * (1 - 2 * pad) / max(iw, ih)
    items = transform_items(items, compose(S(k), T(x + (size - iw * k) / 2, y + (size - ih * k) / 2)))
    return [(rrect(x, y, size, size, r or 0.16 * size), bg, border, 1.4 if border else 0)] + paint(items, ink, sage)

def banner(x, y, w, h, bg, ink, sage, logo_h):
    items, iw, ih = put('horizontal', 0, 0, h=logo_h)
    items = transform_items(items, T(x + (w - iw) / 2, y + (h - ih) / 2))
    return [(rrect(x, y, w, h, 10), bg, None, 0)] + paint(items, ink, sage)

def label(text, x, y, cap=8.0, font=FONT_MED, color=CAPTION, tracking=0.12, anchor='start'):
    """Caption as outlines; (x, y) is the start (or centre) of the baseline."""
    p, _ = text_path(text, font, cap, tracking_em=tracking, x0=0.0, baseline=y)
    x0, _, x1, _ = p.bbox()
    dx = x - x0 - ((x1 - x0) / 2 if anchor == 'middle' else 0)
    return [(p.tf(T(dx, 0)), color, None, 0)]


# --------------------------------------------------------------------------
# The sheet  (units: px; layers -> groups -> entries)
# --------------------------------------------------------------------------
def build_sheet():
    W, M = 1600, 50
    L = []                                     # (layer name, [(group name, entries)])
    sup = VARIANTS['color']; cl = VARIANTS['classic']; cld = VARIANTS['classic-on-dark']

    # supplied colours: stacked + horizontal / with descriptor, filled and outline
    y0 = 80; HW = 340
    g = [('label', label('SUPPLIED COLOURS', M, y0 - 24))]
    g.append(('stacked', logo('stacked', M, y0, sup['ink'], sup['sage'], h=170)))
    for row, outline in ((0, False), (1, True)):
        for col, lay in ((0, 'horizontal'), (1, 'horizontal-palermo')):
            g.append((f'{lay}{" outline" if outline else ""}',
                      logo(lay, 262 + col * (HW + 40), y0 + row * 125, sup['ink'], sup['sage'], w=HW, outline=outline)))
    L.append(('Supplied colours', g))

    # classic navy / orange
    x = 1050
    g = [('label', label('CLASSIC NAVY / ORANGE', x, y0 - 24))]
    g.append(('stacked', logo('stacked', x, y0, cl['ink'], cl['sage'], h=170)))
    g.append(('horizontal', logo('horizontal', W - M - 300, y0, cl['ink'], cl['sage'], w=300)))
    g.append(('compact emblem', logo('emblem-compact', W - M - 300, y0 + 125, cl['ink'], cl['sage'], h=98)))
    g.append(('compact emblem on dark', tile(W - M - 98, y0 + 125, 98, 'emblem-compact', cld['ink'], cld['sage'], NIGHT, pad=0.13)))
    L.append(('Classic', g))

    # the six palettes, stacked, with names and colours
    y1 = 400; pitch = (W - 2 * M) / len(PALETTES)
    g = [('label', label('PALETTES  (INK ROLE / SAGE ROLE)', M, y1 - 24))]
    for i, (name, ink, sage) in enumerate(PALETTES):
        cx = M + pitch * (i + 0.5)
        g.append((f'stacked {name}', logo('stacked', cx, y1, ink, sage, h=170, anchor='middle')
                  + label(name, cx, y1 + 200, cap=9.5, color=CAPTION_DARK, tracking=0.02, anchor='middle')
                  + label(f'{ink}  {sage}', cx, y1 + 220, cap=8.0, font=FONT_REG, tracking=0.04, anchor='middle')))
    L.append(('Palettes', g))

    # horizontal: neutral wordmark / two-colour / with descriptor
    y2 = 690; HW = 300; RP = 112
    g = [('label', label('HORIZONTAL  ·  NEUTRAL WORDMARK  ·  TWO COLOURS  ·  WITH DESCRIPTOR', M, y2 - 24))]
    for i, (name, ink, sage) in enumerate(PALETTES):
        y = y2 + i * RP
        g.append((f'horizontal neutral {name}', logo('horizontal', M, y, ink, sage, w=HW, word=NEUTRAL)))
        g.append((f'horizontal {name}', logo('horizontal', M + 340, y, ink, sage, w=HW)))
        g.append((f'horizontal descriptor {name}', logo('horizontal-palermo', M + 680, y, ink, sage, w=HW)))
    L.append(('Horizontal', g))

    # app icons: light and dark tiles
    x = 1110; TS, TG = 128, 28
    g = [('label', label('APP ICONS', x, y2 - 24))]
    for i, (name, ink, sage) in enumerate(PALETTES):
        cx, cy = x + (i % 3) * (TS + TG), y2 + (i // 3) * (TS + TG)
        g.append((f'icon {name}', tile(cx, cy, TS, 'emblem', ink, sage, '#FFFFFF', border=NEUTRAL)))
        g.append((f'icon on dark {name}', tile(cx, cy + 2 * (TS + TG) + 30, TS, 'emblem', *dark_pair(ink, sage), NIGHT)))
    L.append(('App icons', g))

    # on solid colour
    y3 = y2 + 5 * RP + 87 + 80; BW, BH = 440, 130
    g = [('label', label('ON COLOUR', M, y3 - 24))]
    for i, (name, bg, ink, sage) in enumerate(BANNERS):
        g.append((f'on {name}', banner(M + (i % 3) * (BW + 90), y3 + (i // 3) * (BH + 30), BW, BH, bg, ink, sage, 100)))
    L.append(('On colour', g))

    H = y3 + 2 * BH + 30 + M
    return L, (W, H)


# --------------------------------------------------------------------------
# Writers
# --------------------------------------------------------------------------
def write_svg(path, layers, size):
    W, H = size
    o = ['<?xml version="1.0" encoding="UTF-8"?>',
         f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
         f'width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         '<title>QuniPa colour studies</title>',
         f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>']
    for layer, groups in layers:
        o.append(f'<g inkscape:groupmode="layer" inkscape:label="{layer}">')
        for name, entries in groups:
            o.append(f'<g inkscape:label="{name}">')
            for p, fill, stroke, sw in entries:
                a = f'fill="{fill}" fill-rule="evenodd"' if fill else 'fill="none"'
                if stroke: a += f' stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round"'
                o.append(f'<path {a} d="{p.d()}"/>')
            o.append('</g>')
        o.append('</g>')
    o.append('</svg>')
    open(path, 'w', encoding='utf-8').write('\n'.join(o) + '\n')

def write_pdf(path, layers, size, k=0.75):
    W, H = size
    c = rl_canvas.Canvas(path, pagesize=(W * k, H * k), pageCompression=1)
    c.setTitle('QuniPa colour studies'); c.setAuthor('QuniPa research group'); c.setSubject('Logo colour studies')
    c.setLineJoin(1)
    for _, groups in layers:
        for _, entries in groups:
            for p, fill, stroke, sw in entries:
                pa = c.beginPath()
                for s in p.segs:
                    if s[0] == 'M': pa.moveTo(s[1] * k, (H - s[2]) * k)
                    elif s[0] == 'L': pa.lineTo(s[1] * k, (H - s[2]) * k)
                    elif s[0] == 'C': pa.curveTo(s[1] * k, (H - s[2]) * k, s[3] * k, (H - s[4]) * k, s[5] * k, (H - s[6]) * k)
                    else: pa.close()
                if fill: c.setFillColorRGB(*_rgb(fill))
                if stroke: c.setStrokeColorRGB(*_rgb(stroke)); c.setLineWidth(sw * k)
                c.drawPath(pa, stroke=1 if stroke else 0, fill=1 if fill else 0, fillMode=0)
    c.showPage(); c.save()


if __name__ == '__main__':
    if os.path.exists(DIR): shutil.rmtree(DIR)
    os.makedirs(DIR)
    layers, size = build_sheet()
    base = os.path.join(DIR, 'QuniPa_colour_studies')
    write_svg(base + '.svg', layers, size)
    write_pdf(base + '.pdf', layers, size)
    cairosvg.svg2png(url=base + '.svg', write_to=base + '.png', output_width=2 * size[0])
    print('sheet', size, '->', DIR)
