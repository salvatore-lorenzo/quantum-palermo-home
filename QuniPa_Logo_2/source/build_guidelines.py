import os, math
from reportlab.pdfgen import canvas as rl
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont as RLFont
from reportlab.lib.utils import simpleSplit
from build_logo import *

pdfmetrics.registerFont(RLFont('Plex', os.path.join(HERE, 'fonts', 'IBMPlexSans-Regular.ttf')))
pdfmetrics.registerFont(RLFont('Plex-Med', os.path.join(HERE, 'fonts', 'IBMPlexSans-Medium.ttf')))
pdfmetrics.registerFont(RLFont('Plex-Semi', os.path.join(HERE, 'fonts', 'IBMPlexSans-SemiBold.ttf')))

PW, PH = 841.89, 595.28
M = 42
SAGE, INK, NIGHT = BRAND['sage']['hex'], BRAND['ink']['hex'], BRAND['night']['hex']
SAGE_D, PAPER_D = BRAND['sage_d']['hex'], BRAND['paper_d']['hex']
MUTED = '#62665F'; RULE = '#DADDD8'; WASH = '#F4F5F3'

def hexc(c, h): c.setFillColorRGB(*[int(h[i:i+2], 16) / 255 for i in (1, 3, 5)])
def strokec(c, h): c.setStrokeColorRGB(*[int(h[i:i+2], 16) / 255 for i in (1, 3, 5)])

def txt(c, x, y, s, font='Plex', size=9.5, color=INK, tracking=0, align='l'):
    hexc(c, color); t = c.beginText(); t.setFont(font, size); t.setCharSpace(tracking)
    w = pdfmetrics.stringWidth(s, font, size) + tracking * len(s)
    if align == 'c': x -= w / 2
    elif align == 'r': x -= w
    t.setTextOrigin(x, y); t.textOut(s); c.drawText(t)

def para(c, x, y, w, s, font='Plex', size=9.5, lead=13.5, color=INK):
    hexc(c, color); yy = y
    for line in simpleSplit(s, font, size, w):
        t = c.beginText(); t.setFont(font, size); t.setTextOrigin(x, yy); t.textOut(line); c.drawText(t); yy -= lead
    return yy

def draw(c, items, size, x, ytop, width, pal, ax=1.0, ay=1.0, rot=0):
    """Draw logo items (y-down units) with top-left at (x, ytop) in PDF space, scaled to `width` pt."""
    k = width / size[0]
    c.saveState()
    if rot:
        cx_, cy_ = x + size[0] * k / 2, ytop - size[1] * k / 2
        c.translate(cx_, cy_); c.rotate(rot); c.translate(-cx_, -cy_)
    for name, p, role in items:
        pa = c.beginPath()
        for s in p.segs:
            X = lambda v: x + v * k * ax; Y = lambda v: ytop - v * k * ay
            if s[0] == 'M': pa.moveTo(X(s[1]), Y(s[2]))
            elif s[0] == 'L': pa.lineTo(X(s[1]), Y(s[2]))
            elif s[0] == 'C': pa.curveTo(X(s[1]), Y(s[2]), X(s[3]), Y(s[4]), X(s[5]), Y(s[6]))
            else: pa.close()
        hexc(c, pal[role]); c.drawPath(pa, stroke=0, fill=1, fillMode=0)
    c.restoreState()

def PAL(v): V = VARIANTS[v]; return {r: V[r] for r in ROLES}
def ONE(col): return {r: col for r in ROLES}

LOG = {n: finish(LAYOUTS[n]()) for n in LAYOUTS}

def part(lay, name):
    """bbox of one named part in a finished layout (layout units)."""
    return bbox_of([it for it in LOG[lay][0] if it[0] == name])

def to_pdf(lay, x, ytop, width, ux, uy):
    k = width / LOG[lay][1][0]
    return x + ux * k, ytop - uy * k

def mid(b): return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2

X_UNIT = GEOM['node_d'][0]       # clear-space unit x: outer diameter of a large node
MIN_SIZES = [('Horizontal', '40 mm wide', '180 px wide'),
             ('Horizontal + descriptor', '58 mm wide', '260 px wide'),
             ('Stacked', '25 mm wide', '110 px wide'),
             ('Wordmark only', '18 mm wide', '80 px wide'),
             ('Emblem (full)', '13 mm', '56 px'),
             ('Emblem (compact)', '6 mm', '24 px'),
             ('Monogram qp', '4 mm', '16 px')]

def header(c, n, label, title):
    txt(c, M, PH - M - 4, f'{n:02d}', 'Plex-Med', 8, SAGE, 1.2)
    txt(c, M + 22, PH - M - 4, label.upper(), 'Plex-Med', 8, MUTED, 1.6)
    txt(c, M, PH - M - 34, title, 'Plex-Semi', 22, INK)
    strokec(c, RULE); c.setLineWidth(0.6); c.line(M, PH - M - 48, PW - M, PH - M - 48)

def footer(c, n):
    strokec(c, RULE); c.setLineWidth(0.6); c.line(M, M - 4, PW - M, M - 4)
    txt(c, M, M - 18, 'QuniPa  ·  Logo guidelines  ·  v2.0  ·  October 2026', 'Plex', 7.5, MUTED)
    txt(c, PW - M, M - 18, str(n), 'Plex-Med', 7.5, MUTED, align='r')

def rect(c, x, y, w, h, fill=None, stroke=None, lw=0.6, r=0, dash=None):
    c.saveState()
    if fill: hexc(c, fill)
    if stroke: strokec(c, stroke); c.setLineWidth(lw)
    if dash: c.setDash(*dash)
    (c.roundRect if r else c.rect)(x, y, w, h, *( (r,) if r else ()), fill=1 if fill else 0, stroke=1 if stroke else 0)
    c.restoreState()

def cross(c, x, y, s=7):
    c.saveState(); c.setStrokeColorRGB(.78, .16, .16); c.setLineWidth(1.6)
    c.line(x - s, y - s, x + s, y + s); c.line(x - s, y + s, x + s, y - s); c.restoreState()
def tick(c, x, y, s=7):
    c.saveState(); c.setStrokeColorRGB(.1, .55, .3); c.setLineWidth(1.8)
    c.line(x - s, y, x - s * .3, y - s * .7); c.line(x - s * .3, y - s * .7, x + s, y + s * .8); c.restoreState()

def badge(c, n, x, y, col=INK):
    c.saveState(); hexc(c, '#FFFFFF'); strokec(c, col); c.setLineWidth(0.9); c.circle(x, y, 7.2, fill=1, stroke=1); c.restoreState()
    txt(c, x, y - 2.7, str(n), 'Plex-Med', 7.5, col, 0, 'c')

# ======================================================================
def build(path):
    c = rl.Canvas(path, pagesize=(PW, PH), pageCompression=1)
    c.setTitle('QuniPa – Logo guidelines'); c.setAuthor('QuniPa research group'); c.setSubject('Logo guidelines v2.0')

    # ---------------- 1 COVER ----------------
    items, size = LOG['horizontal']
    w = 520; draw(c, items, size, (PW - w) / 2, PH / 2 + 92, w, PAL('color'))
    strokec(c, RULE); c.line(PW / 2 - 24, PH / 2 - 70, PW / 2 + 24, PH / 2 - 70)
    txt(c, PW / 2, PH / 2 - 92, 'LOGO GUIDELINES', 'Plex-Med', 10, INK, 3.2, 'c')
    txt(c, PW / 2, PH / 2 - 112, 'Version 2.0  ·  October 2026', 'Plex', 8.5, MUTED, 0, 'c')
    c.showPage()

    # ---------------- 2 ANATOMY ----------------
    header(c, 1, 'The mark', 'Two orbits, two strands')
    ew = 290; ex, ey = M + 10, PH - 112
    items, size = LOG['emblem']; draw(c, items, size, ex, ey, ew, PAL('color'))
    ww = 340; wx0, wy0 = 420, PH - 112
    wm_items, wsize = LOG['wordmark']; draw(c, wm_items, wsize, wx0, wy0, ww, PAL('color'))
    E = lambda u: to_pdf('emblem', ex, ey, ew, *u)
    W = lambda u: to_pdf('wordmark', wx0, wy0, ww, *u)
    ox, oy, orr = GEOM['orbits'][0]; eo = finish_offset(build_emblem())
    badge(c, 1, *E((ox + eo[0] + orr * math.cos(-0.6), oy + eo[1] + orr * math.sin(-0.6))))
    badge(c, 2, *E(mid(part('emblem', 'spoke-ink'))))
    badge(c, 3, *E(mid(part('emblem', 'outer-node-ink'))))
    badge(c, 4, *E(mid(part('emblem', 'mono-p'))))
    badge(c, 5, *W(mid(part('wordmark', 'letter-q'))))
    badge(c, 6, *W(mid(part('wordmark', 'letter-n'))))
    rows = [
        (1, 'Two orbits', 'Two concentric circles, outer and inner, drawn with a single stroke weight and round ends.'),
        (2, 'Two strands', 'One per colour. Each follows part of the outer orbit, steps inward through a short spoke and continues on the inner orbit, so the two strands interlock.'),
        (3, 'Nodes', 'Hollow rings, true openings: a large node on the outer orbit and a smaller one on the inner orbit for each strand.'),
        (4, 'qp monogram', 'The two initials inside the inner orbit, staggered along the diagonal: q in Ink, p in Sage.'),
        (5, 'Initials in Sage', 'In the wordmark both initials, q and p, are Sage, echoing the colour of the emblem’s p.'),
        (6, 'Letters in Ink', 'u, n, i, a are Ink. All six letters share one x-height and one stroke weight.'),
    ]
    y = PH - 250
    for n, h, t in rows:
        badge(c, n, 420 + 7, y + 3)
        txt(c, 440, y, h, 'Plex-Semi', 9.5, INK)
        y = para(c, 440, y - 13, 360, t, 'Plex', 8.8, 12.2, MUTED) - 7
    txt(c, M, M + 6, 'Geometry, colours and proportions are those of the supplied artwork; this document describes how to use them.', 'Plex', 8, MUTED)
    footer(c, 2); c.showPage()

    # ---------------- 3 CLEAR SPACE & MIN SIZE ----------------
    header(c, 2, 'Space and size', 'Clear space and minimum size')
    items, size = LOG['horizontal']; lw_ = 400; lx, ly = M + 30, PH - 136
    k = lw_ / size[0]; xu = X_UNIT * k
    mgu = MARGIN * max(size) / (1 + 2 * MARGIN); mg = mgu * k
    L_, R_ = lx + mg, lx + size[0] * k - mg
    T_, B_ = ly - mg, ly - size[1] * k + mg
    rect(c, L_ - xu, B_ - xu, R_ - L_ + 2 * xu, T_ - B_ + 2 * xu, fill=WASH, stroke='#9AA097', lw=0.6, dash=([3, 3], 0))
    draw(c, items, size, lx, ly, lw_, PAL('color'))
    c.saveState(); hexc(c, SAGE); c.setFillAlpha(0.22)
    c.rect(L_ - xu, T_, xu, xu); c.rect(R_, B_ - xu, xu, xu); c.restoreState()
    txt(c, L_ - xu / 2, T_ + xu / 2 - 3.5, 'x', 'Plex-Med', 10, INK, 0, 'c')
    txt(c, R_ + xu / 2, B_ - xu / 2 - 3.5, 'x', 'Plex-Med', 10, INK, 0, 'c')
    nb = part('horizontal', 'outer-node-sage'); ncx, ncy = to_pdf('horizontal', lx, ly, lw_, *mid(nb))
    c.saveState(); strokec(c, INK); c.setLineWidth(0.6); c.setDash(1.5, 1.5)
    c.circle(ncx, ncy, xu / 2 + 2.5, fill=0, stroke=1)
    c.setDash(); c.line(L_ - xu + 3, ncy - xu / 2 - 4, L_ - 3, ncy - xu / 2 - 4)
    for xx in (L_ - xu + 3, L_ - 3): c.line(xx, ncy - xu / 2 - 6.5, xx, ncy - xu / 2 - 1.5)
    c.restoreState()
    txt(c, L_ - xu / 2, ncy - xu / 2 - 14, 'x', 'Plex-Med', 9, INK, 0, 'c')
    para(c, M, B_ - xu - 22, 440,
         'Keep a clear margin of x on every side, where x is the outer diameter of one large node (about one sixth of the emblem’s height, '
         'or half the x-height of the wordmark). For the wordmark on its own, x is half the x-height of its letters. '
         'Nothing other than the background may enter this zone.',
         'Plex', 9, 12.8, INK)
    tx = 530; ty = PH - 100
    txt(c, tx, ty, 'MINIMUM SIZES', 'Plex-Med', 8, MUTED, 1.4)
    rowsT = [('Version', 'Print', 'Screen')] + [(n, p, s) for n, p, s in MIN_SIZES]
    yy = ty - 18
    for i, (a, b, d) in enumerate(rowsT):
        f = 'Plex-Med' if i == 0 else 'Plex'; col = MUTED if i == 0 else INK
        txt(c, tx, yy, a, f, 8.8, col); txt(c, tx + 128, yy, b, f, 8.8, col); txt(c, tx + 208, yy, d, f, 8.8, col)
        strokec(c, RULE); c.setLineWidth(0.5); c.line(tx, yy - 5.5, PW - M, yy - 5.5); yy -= 19
    para(c, tx, yy - 6, PW - M - tx,
         'Below its minimum, switch to a smaller version rather than shrinking further: horizontal → stacked → full emblem → compact emblem → monogram. '
         'Minimums were set by rendering each version at real pixel sizes and checking that the node openings, the gaps between the orbits and the i-dot stay distinct.',
         'Plex', 8.4, 11.8, MUTED)
    sx = M + 30; sy = 130
    txt(c, sx, sy + 38, 'VERSIONS FOR SMALL SIZES', 'Plex-Med', 8, MUTED, 1.4)
    xcur = sx
    for lay, wpt, cap in [('emblem', 58, 'Full emblem'), ('emblem-compact', 46, 'Compact'), ('monogram', 34, 'Monogram')]:
        it, sz = LOG[lay]; draw(c, it, sz, xcur, sy + 22, wpt, PAL('color'))
        txt(c, xcur, sy - 52, cap, 'Plex', 7.8, MUTED)
        xcur += wpt + 46
    para(c, xcur + 10, sy + 18, 300, 'The compact emblem keeps the whole drawing but makes the orbit strokes 1.4 times heavier and the node openings slightly wider, '
         'so it survives at favicon sizes. The monogram is for the very smallest marks.', 'Plex', 8.4, 11.8, MUTED)
    footer(c, 3); c.showPage()

    # ---------------- 4 COLOUR ----------------
    header(c, 3, 'Colour', 'Palette and specifications')
    def lum(h):
        r, g, b = [int(h[i:i+2], 16) / 255 for i in (1, 3, 5)]
        f = lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
    def cr(a, b):
        la, lb = sorted((lum(a), lum(b)), reverse=True); return (la + 0.05) / (lb + 0.05)
    rgbs = lambda h: tuple(int(h[i:i+2], 16) for i in (1, 3, 5))
    cards = [('QuniPa Sage', SAGE, BRAND['sage']['cmyk'], 'K 70', VARIANTS['gray']['sage']),
             ('QuniPa Ink', INK, BRAND['ink']['cmyk'], 'K 95', VARIANTS['gray']['ink'])]
    cw, ch = (PW - 2 * M - 12) / 2, 150; x0 = M; y0 = PH - 112 - ch
    for i, (nm, hx, cm, gy, gscreen) in enumerate(cards):
        x = x0 + i * (cw + 12)
        rect(c, x, y0 + 74, cw, 76, fill=hx)
        txt(c, x + 12, y0 + 128, nm, 'Plex-Semi', 11, '#FFFFFF')
        yy = y0 + 62
        for lab, val in [('HEX', hx), ('RGB', '%d  %d  %d' % rgbs(hx)), ('CMYK', 'C%d  M%d  Y%d  K%d' % cm),
                         ('Grayscale', f'{gy} %   (screen {gscreen})'), ('On white contrast', '%.1f : 1' % cr(hx, '#FFFFFF'))]:
            txt(c, x, yy, lab, 'Plex', 8.2, MUTED); txt(c, x + 92, yy, val, 'Plex-Med', 8.8, INK); yy -= 13
    y1 = y0 - 138
    txt(c, M, y1 + 118, 'FOR DARK BACKGROUNDS', 'Plex-Med', 8, MUTED, 1.4)
    dcards = [('Night (background)', NIGHT), ('Sage on dark', SAGE_D), ('Paper (Ink role on dark)', PAPER_D)]
    dw = (PW - 2 * M - 24) / 3
    for i, (nm, hx) in enumerate(dcards):
        x = M + i * (dw + 12)
        rect(c, x, y1 + 40, dw, 60, fill=hx, stroke=RULE if hx == PAPER_D else None)
        txt(c, x + 10, y1 + 78, nm, 'Plex-Semi', 9.5, '#FFFFFF' if hx == NIGHT else NIGHT)
        txt(c, x, y1 + 26, hx + '   ' + '%d %d %d' % rgbs(hx), 'Plex-Med', 8.4, INK)
        if hx != NIGHT: txt(c, x, y1 + 13, 'contrast on Night  %.1f : 1' % cr(hx, NIGHT), 'Plex', 8, MUTED)
    notes = ('Sage and Ink are used exactly as supplied. Sage is a gray with a slight green cast; at %.1f : 1 on white it is strong enough for the large letters and for text, '
             'but Ink remains the colour for body text. Because the palette is close to neutral, the grayscale files differ only slightly from full colour: use them where a strictly '
             'neutral or K-only print is required.  The dark-background colours keep the hue of the supplied ones and only change lightness (OKLCH). '
             'CMYK builds were derived with the FOGRA39 (coated) profile, relative colorimetric with black-point compensation, then rounded to 5 %%. Ink is a four-colour dark; for '
             'one-colour jobs use the black files. Always proof, and match to a physical swatch book if exact colour is critical. No spot-colour (Pantone) equivalents are specified.') % cr(SAGE, '#FFFFFF')
    para(c, M, y1 - 10, PW - 2 * M, notes, 'Plex', 8.3, 11.6, MUTED)
    footer(c, 4); c.showPage()

    # ---------------- 5 VERSIONS ----------------
    header(c, 4, 'Versions', 'Layouts and colour variants')
    caps = {'horizontal': 'Horizontal  (primary)', 'horizontal-descriptor': 'Horizontal + descriptor', 'wordmark': 'Wordmark only',
            'stacked': 'Stacked', 'emblem': 'Emblem', 'emblem-compact': 'Compact emblem', 'monogram': 'Monogram'}
    rowA = [('horizontal', M, 220), ('horizontal-descriptor', M + 262, 220), ('wordmark', M + 524, 170)]
    rowB = [('stacked', M, 108), ('emblem', M + 262, 104), ('emblem-compact', M + 410, 92), ('monogram', M + 540, 70)]
    for row, ytop, capy in ((rowA, PH - 104, PH - 190), (rowB, PH - 214, PH - 344)):
        for lay, x, wd in row:
            it, sz = LOG[lay]; draw(c, it, sz, x, ytop, wd, PAL('color'))
            txt(c, x, capy, caps[lay], 'Plex-Med', 8, MUTED)
    vy = 140
    txt(c, M, vy + 46, 'COLOUR VARIANTS', 'Plex-Med', 8, MUTED, 1.4); txt(c, M + 100, vy + 46, 'every version is supplied in each', 'Plex', 8, MUTED)
    vlist = [('color', 'Full colour', '#FFFFFF'), ('color-on-dark', 'Colour, for dark', NIGHT), ('gray', 'Grayscale', '#FFFFFF'),
             ('gray-on-dark', 'Gray, for dark', NIGHT), ('black', 'Black', '#FFFFFF'), ('white', 'White', NIGHT)]
    it, sz = LOG['horizontal']; gx = 8; tw = (PW - 2 * M - 5 * gx) / 6; th = 56
    for i, (v, cap, bg) in enumerate(vlist):
        x = M + i * (tw + gx)
        rect(c, x, vy - 12, tw, th, fill=bg, stroke=RULE)
        draw(c, it, sz, x + 10, vy - 12 + th - 13, tw - 20, PAL(v))
        txt(c, x, vy - 26, cap, 'Plex', 7.8, MUTED)
    para(c, M, 92, PW - 2 * M, f'Use full colour on white or very light backgrounds. On dark backgrounds always use the “for dark” variants (recommended background: Night {NIGHT}, or any dark of similar depth): '
         'in full colour the Ink parts would disappear. On photographs or coloured backgrounds use black or white, whichever contrasts more. '
         'Grayscale is for documents printed without colour; black and white are for one-colour jobs, engraving, stamps and embroidery.',
         'Plex', 8.4, 11.8, MUTED)
    footer(c, 5); c.showPage()

    # ---------------- 6 TYPOGRAPHY ----------------
    header(c, 5, 'Typography', 'Lettering and typeface')
    wi, wsz = LOG['wordmark']; draw(c, wi, wsz, M, PH - 118, 330, PAL('color'))
    para(c, M, PH - 118 - 330 * wsz[1] / wsz[0] - 24, 330,
         'The wordmark is lettering in a geometric, squared style: all six letters share one x-height and one stroke weight, with softly rounded corners; '
         'q and p descend a third of the x-height below the baseline. The inner orbit of the emblem has the same radius as this x-height. '
         'The wordmark is supplied as outlined artwork, so no font needs to be installed. Reproduce it only from the supplied files and never retype it.',
         'Plex', 9, 12.8, INK)
    tx = 440
    txt(c, tx, PH - 116, 'COMPANION TYPEFACE (descriptor and text)', 'Plex-Med', 8, MUTED, 1.4)
    txt(c, tx, PH - 146, 'IBM Plex Sans', 'Plex-Semi', 24, INK)
    txt(c, tx, PH - 168, 'Regular  ·  Medium  ·  SemiBold', 'Plex', 10, MUTED)
    y = para(c, tx, PH - 192, 360,
             'Used for the optional “Research Group” descriptor (Medium, capitals, letter-spaced to the width of the wordmark) and recommended for headings, slides and posters so that text sits comfortably beside the logo. '
             'Licence: SIL Open Font License 1.1: free for any use, including embedding, with no restrictions on documents or web. Download: github.com/IBM/plex.',
             'Plex', 9, 12.8, INK)
    y -= 6
    para(c, tx, y, 360, 'Where Plex is unavailable (for example, a colleague’s PowerPoint), fall back to Arial or Helvetica. Do not substitute a rounded or decorative face.', 'Plex', 9, 12.8, MUTED)
    rect(c, tx, 100, PW - M - tx, 120, fill=WASH)
    txt(c, tx + 16, 192, 'Aa  Bb  Qq  Pp  0123', 'Plex-Semi', 20, INK)
    txt(c, tx + 16, 166, 'The quick brown fox jumps over the lazy dog.', 'Plex', 11, INK)
    txt(c, tx + 16, 148, 'RESEARCH GROUP', 'Plex-Med', 9, INK, 3.2)
    lay_horizontal('RESEARCH GROUP')
    txt(c, tx + 16, 120, 'Descriptor: Plex Medium, capitals, +%.2f em tracking (fitted to the wordmark width).' % lay_horizontal.tracking, 'Plex', 8, MUTED)
    para(c, M, 130, 330, 'The descriptor text “RESEARCH GROUP” is a placeholder; edit it in source/build_logo.py and rebuild.', 'Plex', 8, 11, MUTED)
    footer(c, 6); c.showPage()

    # ---------------- 7 DO / DON'T ----------------
    header(c, 6, 'Usage', 'Use it as supplied')
    it, sz = LOG['horizontal']
    tw, th = 244, 100; gx, gy = 12, 22
    def tile(i, row, bg, caption, ok, fn):
        x = M + i * (tw + gx); y = PH - 104 - row * (th + gy + 14)
        rect(c, x, y - th, tw, th, fill=bg, stroke=RULE)
        fn(x, y)
        (tick if ok else cross)(c, x + tw - 14, y - 14, 6)
        txt(c, x, y - th - 13, caption, 'Plex', 8.4, INK)
    lw = 160
    def center(x, y, ax=1, ay=1, rot=0, pal=None, w=lw):
        hgt = w * sz[1] / sz[0] * ay; draw(c, it, sz, x + (tw - w * ax) / 2, y - (th - hgt) / 2, w, pal or PAL('color'), ax, ay, rot)
    tile(0, 0, '#FFFFFF', 'On white or light backgrounds: full colour.', True, lambda x, y: center(x, y))
    tile(1, 0, NIGHT, 'On dark backgrounds: the “for dark” variant.', True, lambda x, y: center(x, y, pal=PAL('color-on-dark')))
    tile(2, 0, '#4E6E8E', 'On colour or photographs: white (or black).', True, lambda x, y: center(x, y, pal=PAL('white')))
    tile(0, 1, '#FFFFFF', 'Don’t stretch, squash or skew.', False, lambda x, y: center(x, y, ax=1.3, ay=0.78))
    tile(1, 1, '#FFFFFF', 'Don’t recolour, or swap Sage and Ink.', False, lambda x, y: center(x, y, pal={'sage': '#1F6FB2', 'ink': '#C4501A'}))
    tile(2, 1, '#FFFFFF', 'Don’t rotate or tilt.', False, lambda x, y: center(x, y, rot=-10, w=150))
    def shadow(x, y):
        center(x + 3, y - 3, pal=ONE('#C2C6BF')); center(x, y)
    tile(0, 2, '#FFFFFF', 'Don’t add shadows, outlines, glows or gradients.', False, shadow)
    tile(1, 2, NIGHT, 'Don’t use full colour on dark backgrounds.', False, lambda x, y: center(x, y))
    def retype(x, y):
        e, esz = LOG['emblem']; ew = 70
        draw(c, e, esz, x + 24, y - (th - ew * esz[1] / esz[0]) / 2, ew, PAL('color')); txt(c, x + 112, y - th / 2 - 8, 'QuniPa', 'Plex-Semi', 30, INK)
    tile(2, 2, '#FFFFFF', 'Don’t retype the name or rebuild the lockup.', False, retype)
    footer(c, 7); c.showPage()

    # ---------------- 8 PRODUCTION NOTES ----------------
    header(c, 7, 'Production', 'From the supplied artwork to these files')
    ew = 230; ex, ey = M + 10, PH - 118
    items, size = LOG['emblem']; draw(c, items, size, ex, ey, ew, PAL('color'))
    # construction: the two orbit circles and their centre
    k = ew / size[0]; eo = finish_offset(build_emblem())
    c.saveState(); strokec(c, '#B0362E'); c.setLineWidth(0.6)
    for i, (ox, oy, r_) in enumerate(GEOM['orbits']):
        px, py = to_pdf('emblem', ex, ey, ew, ox + eo[0], oy + eo[1])
        c.setDash(2, 2); c.circle(px, py, r_ * k, fill=0, stroke=1)
        if i == 0: c.setDash(); c.line(px - 5, py, px + 5, py); c.line(px, py - 5, px, py + 5)
    c.restoreState()
    yy = ey - size[1] * k - 22
    for line in ('Units: px of the supplied artwork.',
                 'Orbit radii %.1f and %.1f; the inner radius equals the wordmark x-height (%.1f).' % (GEOM['orbits'][0][2], GEOM['orbits'][1][2], XH_BASE - XH_TOP),
                 'One stroke for every arc, spoke and node: %.2f, round ends.' % GEOM['stroke'],
                 'Node outer diameters %.1f (large) and %.1f (small).' % tuple(GEOM['node_d'])):
        txt(c, ex, yy, line, 'Plex', 7.8, MUTED); yy -= 11
    notes = [
        ('Source.', 'The supplied Inkscape file (source/artwork/QuniPa_supplied_horizontal.svg) is the reference. Every deliverable is generated from it by source/build_logo.py, so a change to the artwork means a rebuild, not a redraw.'),
        ('Outlines.', 'Live strokes (arcs, nodes, spokes) were rebuilt as exact filled outlines, and the nested, rotated and scaled groups were flattened. Rendered against the supplied file, the result differs only in edge anti-aliasing.'),
        ('Colours.', 'Sage #6F756C and Ink #2C2C2C are used as supplied. The dark-background, grayscale and CMYK values were derived (source/derive_colours.py).'),
        ('Versions.', 'Descriptor, stacked, emblem, monogram and wordmark versions reuse the supplied parts without redrawing. Only the compact emblem changes weights.'),
        ('Clean files.', 'Editor data and embedded metadata were left out of the deliverables; the supplied file is kept unchanged in source/artwork.'),
        ('Icons.', 'favicon.svg switches to the dark-background colours when the browser is in dark mode. The PNG and ICO icons are transparent and meant for light backgrounds.'),
    ]
    tx = M + 300; y = PH - 118
    for h, t in notes:
        txt(c, tx, y, h, 'Plex-Semi', 8.8, INK)
        y = para(c, tx + 72, y, PW - M - tx - 72, t, 'Plex', 8.6, 11.8, MUTED) - 8
    footer(c, 8); c.showPage()
    c.save()


if __name__ == '__main__':
    build(os.path.join(OUT, 'QuniPa_Logo_Guidelines.pdf')); print('ok')
