#!/usr/bin/env python3
"""
QuniPa logo v2 – how the derived colours were obtained (run once; the results are written into build_logo.py
and COLOR_SPECIFICATIONS.txt by hand).
  * on-dark and grayscale colours: OKLCH lightness changes that keep the supplied hue and chroma
    (chroma is reduced only where the lighter colour would fall outside sRGB)
  * CMYK: sRGB -> FOGRA39 (coated), relative colorimetric with black-point compensation, rounded to 5 %
  * grayscale K: the K-only tint (5 % steps) that prints closest to the screen gray
Needs Pillow (with littleCMS) and a FOGRA39 profile; TeX Live ships one (colorprofiles package).
"""
import math, sys
from PIL import Image, ImageCms

FOGRA39 = sys.argv[1] if len(sys.argv) > 1 else '/usr/local/texlive/2026/texmf-dist/tex/generic/colorprofiles/FOGRA39L_coated.icc'

SAGE, INK = '#6F756C', '#2C2C2C'          # as supplied
NAVY, ORANGE = '#1D3A8C', '#D45500'        # classic palette: the first QuniPa logo (Ink role, Sage role)
NIGHT = '#161916'                          # reference dark background


def rgb(h): return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
def hexs(c): return '#%02X%02X%02X' % tuple(c)

def lin(v):
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
def unlin(v):
    v = max(0.0, min(1.0, v))
    return round(255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055))

def lum(h):
    r, g, b = (lin(v) for v in rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b
def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)

def to_oklch(h):
    r, g, b = (lin(v) for v in rgb(h))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return L, math.hypot(A, B), math.atan2(B, A)

def oklch_lin(L, C, H):
    A, B = C * math.cos(H), C * math.sin(H)
    l = (L + 0.3963377774 * A + 0.2158037573 * B) ** 3
    m = (L - 0.1055613458 * A - 0.0638541728 * B) ** 3
    s = (L - 0.0894841775 * A - 1.2914855480 * B) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)

def from_oklch(L, C, H):
    return hexs(unlin(v) for v in oklch_lin(L, C, H))

def with_L(h, L):
    _, C, H = to_oklch(h)
    while C > 0 and any(v < 0 or v > 1 for v in oklch_lin(L, C, H)): C -= 0.001
    return from_oklch(L, C, H)

def neutral(h):
    """Neutral gray with the same OKLCH lightness."""
    return from_oklch(to_oklch(h)[0], 0.0, 0.0)


srgb = ImageCms.createProfile('sRGB')
cmyk_p = ImageCms.getOpenProfile(FOGRA39)
flags = ImageCms.Flags.BLACKPOINTCOMPENSATION if hasattr(ImageCms, 'Flags') else ImageCms.FLAGS['BLACKPOINTCOMPENSATION']
to_cmyk = ImageCms.buildTransform(srgb, cmyk_p, 'RGB', 'CMYK', renderingIntent=1, flags=flags)
to_rgb = ImageCms.buildTransform(cmyk_p, srgb, 'CMYK', 'RGB', renderingIntent=1, flags=flags)

def cmyk(h):
    px = ImageCms.applyTransform(Image.new('RGB', (1, 1), rgb(h)), to_cmyk).getpixel((0, 0))
    return tuple(int(5 * round(v / 255 * 100 / 5)) for v in px)

def k_only(h):
    target = lum(h)
    best = None
    for k in range(0, 101, 5):
        c = ImageCms.applyTransform(Image.new('CMYK', (1, 1), (0, 0, 0, round(k * 2.55))), to_rgb).getpixel((0, 0))
        d = abs(lum(hexs(c)) - target)
        if best is None or d < best[0]: best = (d, k)
    return best[1]


if __name__ == '__main__':
    sage_d = with_L(SAGE, 0.74)           # sage for dark backgrounds
    paper_d = '#F2F3F0'                   # letters for dark backgrounds (ink role)
    gray_sage, gray_ink = neutral(SAGE), neutral(INK)
    gray_sage_d, gray_ink_d = neutral(sage_d), neutral(paper_d)
    print('supplied   sage %s  ink %s' % (SAGE, INK))
    print('OKLCH      sage L=%.3f C=%.4f   ink L=%.3f' % (to_oklch(SAGE)[0], to_oklch(SAGE)[1], to_oklch(INK)[0]))
    print('on white   sage %.1f:1  ink %.1f:1' % (contrast(SAGE, '#FFFFFF'), contrast(INK, '#FFFFFF')))
    print('on dark    night %s  sage %s (%.1f:1)  paper %s (%.1f:1)' % (NIGHT, sage_d, contrast(sage_d, NIGHT), paper_d, contrast(paper_d, NIGHT)))
    print('gray       sage %s  ink %s' % (gray_sage, gray_ink))
    print('gray dark  sage %s  ink %s' % (gray_sage_d, gray_ink_d))
    print('CMYK       sage C%d M%d Y%d K%d   ink C%d M%d Y%d K%d' % (*cmyk(SAGE), *cmyk(INK)))
    print('K only     sage K%d  ink K%d' % (k_only(gray_sage), k_only(gray_ink)))
    orange_d, navy_d = with_L(ORANGE, 0.72), with_L(NAVY, 0.80)
    print('classic    orange %s (%.1f:1 on white)  navy %s (%.1f:1)' % (ORANGE, contrast(ORANGE, '#FFFFFF'), NAVY, contrast(NAVY, '#FFFFFF')))
    print('classic dk orange %s (%.1f:1 on Night)  navy %s (%.1f:1)' % (orange_d, contrast(orange_d, NIGHT), navy_d, contrast(navy_d, NIGHT)))
    print('CMYK       orange C%d M%d Y%d K%d   navy C%d M%d Y%d K%d' % (*cmyk(ORANGE), *cmyk(NAVY)))
