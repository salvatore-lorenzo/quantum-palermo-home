QUNIPA LOGO PACKAGE v2.0  (sage / ink orbit emblem, lowercase wordmark)

QuniPa_MASTER_horizontal_color.svg   master vector (primary logo, full colour)
QuniPa_Logo_Guidelines.pdf           usage guidelines (anatomy, clear space, sizes, colour, type, do/don't, production notes)
COLOR_SPECIFICATIONS.txt             HEX / RGB / CMYK, typefaces, sizes
logos/<layout>/vector/               SVG, PDF, EPS (RGB, for screen/office use)
logos/<layout>/png/                  transparent PNGs, 3000-4000 px
logos/<layout>/print-cmyk/           CMYK PDF + EPS (full colour, grayscale, black, classic)
web-icons/                           favicon.ico/.svg, PNG ladder 16-512, touch icon, social avatars
web-icons/classic/                   the same set in the classic navy / orange (used by quantum.unipa.it)
colour-studies/                      one sheet (SVG with Inkscape layers, PDF, PNG) of colour explorations: six trial palettes,
                                     app icons, logo on solid colour. A playground, not part of the identity or the guidelines
source/                              the supplied artwork, build scripts (python3 build_logo.py) and fonts with OFL licence

Layouts: horizontal, horizontal-descriptor, stacked, emblem, emblem-compact, monogram, wordmark
Variants: color, color-on-dark, gray, gray-on-dark, black, white,
          classic, classic-on-dark (the new logo in the navy / orange of the first QuniPa logo; not in the guidelines PDF)
File names: qunipa_<layout>_<variant>.<ext>   (CMYK files end _CMYK)
Files are trimmed to the artwork with a 0.5% hairline margin; that margin is NOT the clear space.
The descriptor text "RESEARCH GROUP" is a placeholder (edit in source/build_logo.py).
favicon.svg follows the browser's light/dark mode; the PNG and ICO icons are transparent and meant for light backgrounds.

Source: source/artwork/QuniPa_supplied_horizontal.svg (the supplied Inkscape file, unchanged). Its strokes are rebuilt as
filled outlines and its transforms flattened; nothing is redrawn. The compact emblem is the same drawing with orbit strokes
x1.4 and node openings x1.1.
Rebuild: cd source && python3 build_logo.py && python3 build_icons.py && python3 build_guidelines.py
(needs cairosvg, reportlab, fonttools, pillow; on macOS cairosvg also needs Homebrew's cairo: brew install cairo).
Colour studies: python3 build_studies.py (the palettes are listed at the top of the script).
source/derive_colours.py documents how the derived colours were computed (needs a FOGRA39 ICC profile).
