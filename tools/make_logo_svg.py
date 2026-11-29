#!/usr/bin/env python3
"""Build assets/overlay/Logos/LOGO.svg (README header logo) from the original vector logo.

Source: logo/logo_ingenierie_france_transparent.svg (white strokes, blue/red FRANCE, transparent
background, 1024 x 1024 viewBox, Inkscape). The result looks and is framed like LOGO.png:

- black disc inside the ring;
- black outline 10.5 units wide around the whole drawing (ring, wing tip, snake tail): the
  sticker edge of the PNG, measured at 10-11 units;
- viewBox = the PNG frame, found by registering the drawing on LOGO.png (x0 74.6, y0 77.3,
  side 876.5 units, 1 unit = 1 PNG px; 97.8 % of the white strokes overlap).

Usage: python -I tools/make_logo_svg.py [SOURCE.svg [OUT.svg]]
       (defaults: logo/logo_ingenierie_france_transparent.svg -> assets/overlay/Logos/LOGO.svg)
LOGO.png stays: KiBot's navigate_results logo is documented as PNG only, and a KiCad title block
(.kicad_wks) only embeds bitmaps.
"""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
src = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "logo" / "logo_ingenierie_france_transparent.svg"
out = Path(sys.argv[2]) if len(sys.argv) > 2 else REPO / "skills" / "kicad-kibot" / "assets" / "overlay" / "Logos" / "LOGO.svg"
margin = 10.5
cx, cy, r_disc = 511.5, 515.0, 412.0
vx, vy, side = 74.6, 77.3, 876.5
t = src.read_text(encoding="utf-8")

old = 'width="1024" height="1024" viewBox="0 0 1024 1024">'
assert t.count(old) == 1
t = t.replace(old, f'width="{side:g}" height="{side:g}" viewBox="{vx:g} {vy:g} {side:g} {side:g}">')

start = t.index('<path id="trait"')
end = t.index("/>", start) + 2
trait = t[start:end]
assert 'fill="#ffffff"' in trait
# The drawing path sets its own fill but no stroke, so a <use> of it inherits this black stroke;
# its white fill is painted over by the real path right after.
outline = (f'<use id="contour" href="#trait" xlink:href="#trait" stroke="#000000" stroke-width="{2 * margin:g}" '
           'stroke-linejoin="round" stroke-linecap="round"/>')
if 'xmlns:xlink=' not in t:
    t = t.replace('<svg xmlns="http://www.w3.org/2000/svg"',
                  '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"', 1)
assert "stroke" not in trait
anchor = "<title>Ingénierie France</title>"
assert t.count(anchor) == 1
t = t.replace(anchor, anchor + f'\n  <circle id="disque" cx="{cx:g}" cy="{cy:g}" r="{r_disc:g}" fill="#000000"/>'
                               f'\n  {outline}')
out.write_text(t, encoding="utf-8", newline="\n")
print(out, len(t), "chars")
