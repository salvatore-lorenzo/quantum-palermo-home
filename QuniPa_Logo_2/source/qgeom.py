"""
QuniPa logo v2 – geometry.
The mark is read from the supplied artwork (artwork/QuniPa_supplied_horizontal.svg): live strokes are rebuilt
as exact filled outlines (arcs, rings and round-capped lines), the lettering is taken as drawn, and every
transform is flattened. Coordinates: SVG convention (y points down), units = supplied-artwork px.
"""
import math, re
import xml.etree.ElementTree as ET

# --------------------------------------------------------------------------
# Path container
# --------------------------------------------------------------------------
class Path:
    def __init__(self, segs=None):
        self.segs = segs or []
        self.cur = None

    def M(self, x, y):
        self.segs.append(('M', x, y)); self.cur = (x, y); return self

    def L(self, x, y):
        self.segs.append(('L', x, y)); self.cur = (x, y); return self

    def C(self, x1, y1, x2, y2, x, y):
        self.segs.append(('C', x1, y1, x2, y2, x, y)); self.cur = (x, y); return self

    def Z(self):
        self.segs.append(('Z',)); return self

    def arc(self, cx, cy, r, a0, a1):
        """Circular arc about (cx,cy) from math-angle a0 to a1 (radians, y-down,
        increasing = clockwise on screen). Current point is assumed to be the start."""
        d = a1 - a0
        n = max(1, int(math.ceil(abs(d) / (math.pi / 2) - 1e-9)))
        step = d / n
        k = 4.0 / 3.0 * math.tan(step / 4.0)
        a = a0
        for _ in range(n):
            b = a + step
            x0, y0 = cx + r * math.cos(a), cy + r * math.sin(a)
            x3, y3 = cx + r * math.cos(b), cy + r * math.sin(b)
            x1, y1 = x0 - k * r * math.sin(a), y0 + k * r * math.cos(a)
            x2, y2 = x3 + k * r * math.sin(b), y3 - k * r * math.cos(b)
            self.C(x1, y1, x2, y2, x3, y3)
            a = b
        return self

    def tf(self, m):
        a, b, c, d, e, f = m
        def P(x, y):
            return (a * x + c * y + e, b * x + d * y + f)
        out = Path()
        for s in self.segs:
            if s[0] in ('M', 'L'):
                x, y = P(s[1], s[2]); out.segs.append((s[0], x, y))
            elif s[0] == 'C':
                p1 = P(s[1], s[2]); p2 = P(s[3], s[4]); p3 = P(s[5], s[6])
                out.segs.append(('C', *p1, *p2, *p3))
            else:
                out.segs.append(('Z',))
        return out

    def extend(self, other):
        self.segs.extend(other.segs); return self

    def d(self, prec=3):
        f = lambda v: ('%.*f' % (prec, v)).rstrip('0').rstrip('.') if '.' in ('%.*f' % (prec, v)) else '%.*f' % (prec, v)
        o = []
        for s in self.segs:
            if s[0] == 'Z':
                o.append('Z')
            else:
                o.append(s[0] + ' '.join(f(v) for v in s[1:]))
        return ''.join(o)

    def bbox(self):
        xs, ys = [], []
        cur = None
        for s in self.segs:
            if s[0] in ('M', 'L'):
                cur = (s[1], s[2]); xs.append(cur[0]); ys.append(cur[1])
            elif s[0] == 'C':
                p0 = cur; p1 = (s[1], s[2]); p2 = (s[3], s[4]); p3 = (s[5], s[6])
                for i in range(0, 41):
                    t = i / 40; u = 1 - t
                    xs.append(u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0])
                    ys.append(u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1])
                cur = p3
        return min(xs), min(ys), max(xs), max(ys)


def T(dx=0, dy=0): return (1, 0, 0, 1, dx, dy)
def S(sx, sy=None): return (sx, 0, 0, sx if sy is None else sy, 0, 0)
def R(deg, cx=0.0, cy=0.0):
    a = math.radians(deg); co, si = math.cos(a), math.sin(a)
    return (co, si, -si, co, cx - co * cx + si * cy, cy - si * cx - co * cy)
def compose(*ms):
    """compose(m1, m2, ...) applies m1 first, then m2 ..."""
    def mul(A, B):  # apply A then B
        a1, b1, c1, d1, e1, f1 = A; a2, b2, c2, d2, e2, f2 = B
        return (a2*a1 + c2*b1, b2*a1 + d2*b1, a2*c1 + c2*d1, b2*c1 + d2*d1,
                a2*e1 + c2*f1 + e2, b2*e1 + d2*f1 + f2)
    r = ms[0]
    for m in ms[1:]:
        r = mul(r, m)
    return r
IDENT = (1, 0, 0, 1, 0, 0)


def scale_of(m):
    """Uniform scale factor of a similarity transform."""
    return math.sqrt(abs(m[0] * m[3] - m[1] * m[2]))


# --------------------------------------------------------------------------
# Primitives
# --------------------------------------------------------------------------
def circle(cx, cy, r, cw=True):
    p = Path(); sgn = 1 if cw else -1
    p.M(cx + r, cy); p.arc(cx, cy, r, 0, sgn * 2 * math.pi); p.Z(); return p


def ring(cx, cy, ro, ri):
    return circle(cx, cy, ro, True).extend(circle(cx, cy, ri, False))


def stroke_arc(cx, cy, r, a0, a1, w):
    """Outline of a round-capped stroke of width w along the arc a0 -> a1 (a1 > a0, clockwise on screen)."""
    h = w / 2.0
    U = lambda rr, a: (cx + rr * math.cos(a), cy + rr * math.sin(a))
    E = U(r, a1); S_ = U(r, a0)
    p = Path()
    p.M(*U(r + h, a0))
    p.arc(cx, cy, r + h, a0, a1)
    p.arc(E[0], E[1], h, a1, a1 + math.pi)               # end cap
    p.arc(cx, cy, r - h, a1, a0)
    p.arc(S_[0], S_[1], h, a0 + math.pi, a0 + 2 * math.pi)  # start cap
    p.Z()
    return p


def stroke_line(A, B, w):
    """Outline of a round-capped straight stroke of width w from A to B."""
    h = w / 2.0
    phi = math.atan2(B[1] - A[1], B[0] - A[0])
    U = lambda c, a: (c[0] + h * math.cos(a), c[1] + h * math.sin(a))
    p = Path()
    p.M(*U(A, phi - math.pi / 2))
    p.L(*U(B, phi - math.pi / 2))
    p.arc(B[0], B[1], h, phi - math.pi / 2, phi + math.pi / 2)
    p.L(*U(A, phi + math.pi / 2))
    p.arc(A[0], A[1], h, phi + math.pi / 2, phi + 3 * math.pi / 2)
    p.Z()
    return p


# --------------------------------------------------------------------------
# SVG input: transforms and path data
# --------------------------------------------------------------------------
_NUM = r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?'

def parse_transform(s):
    m = IDENT
    for fn, args in re.findall(r'(\w+)\s*\(([^)]*)\)', s or ''):
        v = [float(x) for x in re.findall(_NUM, args)]
        if fn == 'matrix': t = tuple(v)
        elif fn == 'translate': t = T(v[0], v[1] if len(v) > 1 else 0.0)
        elif fn == 'scale': t = S(v[0], v[1] if len(v) > 1 else None)
        elif fn == 'rotate': t = R(v[0], *(v[1:3] if len(v) > 1 else ()))
        else: raise ValueError('unsupported transform ' + fn)
        m = compose(t, m)          # the right-most transform in the list applies first
    return m


def parse_d(d):
    """SVG path data -> Path (M/L/C only). Supports MLHVCSQTZ, absolute and relative; no arcs."""
    toks = re.findall(r'[MmLlHhVvCcSsQqTtZzAa]|' + _NUM, d)
    p = Path(); i = 0; cmd = None
    x = y = sx = sy = 0.0; last_c = last_q = None
    num = lambda: float(toks[i])
    while i < len(toks):
        if re.match(r'[A-Za-z]', toks[i]):
            cmd = toks[i]; i += 1
            if cmd in 'Zz':
                p.Z(); x, y = sx, sy; last_c = last_q = None; continue
        rel = cmd.islower(); C_ = cmd.upper()
        ox, oy = (x, y) if rel else (0.0, 0.0)
        if C_ == 'A': raise ValueError('arcs are not supported in parse_d')
        if C_ == 'M':
            x, y = ox + float(toks[i]), oy + float(toks[i + 1]); i += 2
            p.M(x, y); sx, sy = x, y; cmd = 'l' if rel else 'L'; last_c = last_q = None
        elif C_ == 'L':
            x, y = ox + float(toks[i]), oy + float(toks[i + 1]); i += 2; p.L(x, y); last_c = last_q = None
        elif C_ == 'H':
            x = ox + float(toks[i]); i += 1; p.L(x, y); last_c = last_q = None
        elif C_ == 'V':
            y = oy + float(toks[i]); i += 1; p.L(x, y); last_c = last_q = None
        elif C_ in 'CS':
            if C_ == 'C':
                x1, y1 = ox + float(toks[i]), oy + float(toks[i + 1]); i += 2
            else:
                x1, y1 = (2 * x - last_c[0], 2 * y - last_c[1]) if last_c else (x, y)
            x2, y2 = ox + float(toks[i]), oy + float(toks[i + 1])
            ex, ey = ox + float(toks[i + 2]), oy + float(toks[i + 3]); i += 4
            p.C(x1, y1, x2, y2, ex, ey); last_c = (x2, y2); last_q = None; x, y = ex, ey
        elif C_ in 'QT':
            if C_ == 'Q':
                qx, qy = ox + float(toks[i]), oy + float(toks[i + 1]); i += 2
            else:
                qx, qy = (2 * x - last_q[0], 2 * y - last_q[1]) if last_q else (x, y)
            ex, ey = ox + float(toks[i]), oy + float(toks[i + 1]); i += 2
            p.C(x + 2 / 3 * (qx - x), y + 2 / 3 * (qy - y), ex + 2 / 3 * (qx - ex), ey + 2 / 3 * (qy - ey), ex, ey)
            last_q = (qx, qy); last_c = None; x, y = ex, ey
    return p


def style_of(el):
    st = dict(kv.split(':', 1) for kv in (el.get('style') or '').split(';') if ':' in kv)
    for k in ('fill', 'stroke', 'stroke-width', 'stroke-linecap'):
        if el.get(k) is not None: st.setdefault(k, el.get(k))
    return {k.strip(): v.strip() for k, v in st.items()}


# --------------------------------------------------------------------------
# Supplied artwork -> outlined items
# --------------------------------------------------------------------------
SVG_NS = '{http://www.w3.org/2000/svg}'
SODI = '{http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd}'
ROLE_OF = {'#6f756c': 'sage', '#2c2c2c': 'ink'}     # supplied colours -> roles


def outline(el, m, weight=1.0, hole=1.0):
    """Filled outline (in artwork coordinates) of one supplied element, its role, and its construction
    (kind 'fill' / 'node' / 'arc' / 'spoke', centre, radius, outer radius and stroke, in artwork units).
    weight scales every stroke; hole scales the openings of the nodes (both 1.0 = as supplied)."""
    st = style_of(el); tag = el.tag.replace(SVG_NS, '')
    if st.get('fill', 'black') not in ('none', ''):
        return parse_d(el.get('d')).tf(m), ROLE_OF[st['fill'].lower()], dict(kind='fill')
    assert st.get('stroke-linecap') == 'round', el.get('id')
    w0 = float(st['stroke-width']); w = w0 * weight; role = ROLE_OF[st['stroke'].lower()]
    if tag == 'circle':
        cx, cy, r = (float(el.get(k)) for k in ('cx', 'cy', 'r'))
        ri = (r - w0 / 2) * hole
        p = ring(cx, cy, ri + w, ri); kind, ro = 'node', ri + w
    elif el.get(SODI + 'type') == 'arc':
        cx, cy, rx, ry = (float(el.get(SODI + k)) for k in ('cx', 'cy', 'rx', 'ry'))
        a0, a1 = float(el.get(SODI + 'start')), float(el.get(SODI + 'end'))
        assert abs(rx - ry) < 1e-6, el.get('id')
        if a1 < a0: a1 += 2 * math.pi
        p = stroke_arc(cx, cy, rx, a0, a1, w); kind, r, ro = 'arc', rx, rx + w / 2
    else:   # a straight segment (drawn as a degenerate cubic)
        segs = parse_d(el.get('d')).segs
        A, B = segs[0][1:3], segs[-1][-2:]
        p = stroke_line(A, B, w); kind, cx, cy, r, ro = 'spoke', 0.0, 0.0, 0.0, 0.0
    sc = scale_of(m)
    c = (m[0] * cx + m[2] * cy + m[4], m[1] * cx + m[3] * cy + m[5])
    return p.tf(m), role, dict(kind=kind, c=c, r=r * sc, ro=ro * sc, w=w * sc)


def load_artwork(path, weight=1.0, hole=1.0):
    """Returns dict(orbits=[...], monogram=[...], wordmark=[...]); each item is (id, Path, role),
    plus 'construction': the orbit circles (centre, radius), node outer diameters and the stroke width.
    weight / hole: see outline() (they only affect the orbit system)."""
    root = ET.parse(path).getroot()
    out = dict(orbits=[], monogram=[], wordmark=[])
    def walk(el, m, acc):
        tag = el.tag.replace(SVG_NS, '')
        m = compose(parse_transform(el.get('transform')), m)
        if tag == 'g':
            for ch in el: walk(ch, m, acc)
        elif tag in ('path', 'circle'):
            acc.append(outline(el, m, weight, hole))
    tops = [el for el in root if el.tag.replace(SVG_NS, '') in ('g', 'path')]
    groups = [el for el in tops if el.tag.endswith('g')]
    paths = [el for el in tops if el.tag.endswith('path')]
    walk(groups[0], IDENT, out['orbits'])        # the orbit system (arcs, rings, spokes)
    walk(groups[1], IDENT, out['monogram'])      # q p inside the emblem
    for el in paths: walk(el, IDENT, out['wordmark'])
    # ids: outer/inner by radius (the larger arc circle and the larger nodes sit on the outer orbit)
    info = [g for _, _, g in out['orbits']]
    big = {k: max(g['r'] for g in info if g['kind'] == k) for k in ('arc', 'node')}
    names = []
    for _, role, g in out['orbits']:
        k = g['kind']
        names.append(f'{k}-{role}' if k == 'spoke' else f'{"outer" if g["r"] == big[k] else "inner"}-{k}-{role}')
    out['construction'] = dict(
        orbits=sorted({(round(g['c'][0], 2), round(g['c'][1], 2), round(g['r'], 2)) for g in info if g['kind'] == 'arc'},
                      key=lambda o: -o[2]),
        node_d=sorted({round(2 * g['ro'], 2) for g in info if g['kind'] == 'node'}, reverse=True),
        stroke=info[0]['w'])
    for n in set(names):
        if names.count(n) > 1:
            idx = [i for i, m in enumerate(names) if m == n]
            for j, i in enumerate(idx): names[i] = f'{n}-{j + 1}'
    out['orbits'] = [(n, p, r) for (p, r, _), n in zip(out['orbits'], names)]
    out['monogram'] = [(n, p, r) for (p, r, _), n in zip(out['monogram'], ('mono-q', 'mono-p'))]
    out['wordmark'] = [(n, p, r) for (p, r, _), n in
                       zip(out['wordmark'], ('letter-q', 'letter-u', 'letter-n', 'letter-i', 'letter-p', 'letter-a'))]
    return out


def bbox_of(items):
    bs = [pa.bbox() for _, pa, _ in items]
    return (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))


def transform_items(items, m):
    return [(n, p.tf(m), r) for n, p, r in items]
