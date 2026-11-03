import os, io, struct, shutil
from PIL import Image
from build_logo import *

def svg_for(layout, var='color', pad_frac=0.0, bg=None, square=None):
    items, size = finish(LAYOUTS[layout]())
    V = VARIANTS[var]; pal = {r: V[r] for r in ROLES}
    if square:
        w, h = size; S_ = square; sc = S_ * (1 - 2 * pad_frac) / max(w, h)
        items = transform_items(items, compose(S(sc), T((S_ - w * sc) / 2, (S_ - h * sc) / 2)))
        size = (S_, S_)
    s = svg_string(items, size, pal, 'QuniPa', 'QuniPa icon')
    if bg:
        s = s.replace('<title', f'<rect width="100%" height="100%" fill="{bg}"/><title', 1)
    return s, size

def png_bytes(svg, px):
    return cairosvg.svg2png(bytestring=svg.encode(), output_width=px, output_height=px)

def build_set(d, light, dark):
    """The full icon set in one palette: `light` for light backgrounds, `dark` where the background is dark."""
    os.makedirs(d)
    # favicon.svg (compact emblem): full colour, switching to the on-dark colours when the browser is dark
    s, _ = svg_for('emblem-compact', var=light)
    L, D = VARIANTS[light], VARIANTS[dark]
    for r in ROLES:
        s = s.replace(f'fill="{L[r]}"', f'class="{r}"')
    css = (f'<style>.sage{{fill:{L["sage"]}}}.ink{{fill:{L["ink"]}}}'
           f'@media (prefers-color-scheme:dark){{.sage{{fill:{D["sage"]}}}.ink{{fill:{D["ink"]}}}}}</style>')
    s = s.replace('<title', css + '<title', 1)
    open(os.path.join(d, 'favicon.svg'), 'w').write(s)

    # PNG ladder: monogram at 16, compact emblem at 32+  (transparent)
    for px in (32, 48, 64, 96, 128, 180, 192, 256, 512):
        s, _ = svg_for('emblem-compact', var=light, square=px, pad_frac=0.0)
        open(os.path.join(d, f'icon-{px}.png'), 'wb').write(png_bytes(s, px))
    s, _ = svg_for('monogram', var=light, square=16, pad_frac=0.0)
    open(os.path.join(d, 'icon-16.png'), 'wb').write(png_bytes(s, 16))

    # favicon.ico  (16 = monogram, 32 / 48 = compact emblem) – PNG-compressed ICO entries written by hand
    entries = []
    for px, lay in ((16, 'monogram'), (32, 'emblem-compact'), (48, 'emblem-compact')):
        s, _ = svg_for(lay, var=light, square=px, pad_frac=0.0)
        entries.append((px, png_bytes(s, px)))
    hdr = struct.pack('<HHH', 0, 1, len(entries)); off = 6 + 16 * len(entries); dirs = b''; blob = b''
    for px, data in entries:
        dirs += struct.pack('<BBBBHHII', px, px, 0, 0, 1, 32, len(data), off + len(blob)); blob += data
    open(os.path.join(d, 'favicon.ico'), 'wb').write(hdr + dirs + blob)

    # apple-touch-icon (opaque, 180) and social avatars (opaque, 1024)
    s, _ = svg_for('emblem-compact', var=light, bg='#FFFFFF', square=180, pad_frac=0.14)
    open(os.path.join(d, 'apple-touch-icon-180.png'), 'wb').write(png_bytes(s, 180))
    s, _ = svg_for('emblem', var=light, bg='#FFFFFF', square=1024, pad_frac=0.17)
    open(os.path.join(d, 'social-avatar_light_1024.png'), 'wb').write(png_bytes(s, 1024))
    s, _ = svg_for('emblem', var=dark, bg=BRAND['night']['hex'], square=1024, pad_frac=0.17)
    open(os.path.join(d, 'social-avatar_dark_1024.png'), 'wb').write(png_bytes(s, 1024))


d = os.path.join(OUT, 'web-icons')
if os.path.exists(d): shutil.rmtree(d)
build_set(d, 'color', 'color-on-dark')
build_set(os.path.join(d, 'classic'), 'classic', 'classic-on-dark')    # navy / orange of the first QuniPa logo
print(sorted(os.listdir(d)))
# verify ico
for sub in ('', 'classic'):
    im = Image.open(os.path.join(d, sub, 'favicon.ico')); print(sub or 'sage/ink', 'ico sizes', im.info.get('sizes'))
