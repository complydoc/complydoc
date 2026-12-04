"""Draw the complydoc wordmark in Manrope as outlines, and the files that use it.

The name is set in Manrope SemiBold with -0.02em tracking, then turned into
paths, so the logos look the same everywhere, with or without the font.
Needs fonttools and uharfbuzz, and Manrope's variable font from the landing
page's packages (run `npm ci` in landing/ first). Writes:

    .github/images/logo-light.svg, logo-dark.svg   the README wordmark
    brand/logo/social-preview.svg                  the GitHub card
    brand/logo/wordmark-light.svg, wordmark-dark.svg   the lockup, large
"""

from __future__ import annotations

import io
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parents[2]
WOFF = ROOT / "landing/node_modules/@fontsource-variable/manrope/files/manrope-latin-wght-normal.woff2"
MARK = (
    "M35 84A30 30 0 0 1 9 58A30 30 0 0 1 35 84Z"
    "M43 84A72 72 0 0 1 93 20A72 72 0 0 1 43 84Z"
    "M11 34a13 13 0 1 0 26 0a13 13 0 1 0 -26 0Z"
)


def outline(text: str, weight: int, tracking: float = -0.02) -> tuple[str, float]:
    """The text as one path in 1000-unit em space, baseline at 0, and its width."""
    font = TTFont(WOFF)
    font.flavor = None
    font = instantiateVariableFont(font, {"wght": weight})
    data = io.BytesIO()
    font.save(data)
    face = hb.Face(data.getvalue())
    hbfont = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hbfont, buf, {"kern": True, "liga": True})
    upem = font["head"].unitsPerEm
    k = 1000 / upem
    glyphs = font.getGlyphSet()
    names = font.getGlyphOrder()
    pen = SVGPathPen(glyphs)
    x = 0.0
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        tp = TransformPen(pen, (k, 0, 0, -k, (x + pos.x_offset) * k, -pos.y_offset * k))
        glyphs[names[info.codepoint]].draw(tp)
        x += pos.x_advance + tracking * upem
    width = (x - tracking * upem) * k
    return pen.getCommands(), width


def mark(fill: str, tx: float, ty: float, scale: float) -> str:
    return (
        f'<path fill="{fill}" fill-rule="evenodd" transform="translate({tx:g} {ty:g}) '
        f'scale({scale:g}) translate(-9 -20)" d="{MARK}"/>'
    )


def main() -> None:
    name, width = outline("complydoc", 600)

    # README wordmark: 64 tall, the name at 30px.
    for theme, ink in (("light", "#22272e"), ("dark", "#e9e9e7")):
        blue = "#56b4e0" if theme == "light" else "#a3dcf1"
        w = round(70 + width * 0.03 + 4)
        (ROOT / f".github/images/logo-{theme}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 64" role="img" aria-label="complydoc">\n'
            f"  {mark(blue, 4, 10, 0.6875)}\n"
            f'  <path fill="{ink}" transform="translate(70 43) scale(0.03)" d="{name}"/>\n</svg>\n'
        )

    # The lockup, large, in one colour: the mark 900 units tall beside the name at 1000.
    for theme, ink in (("light", "#0a0a0a"), ("dark", "#ffffff")):
        w = round(1402.1 + width + 80)
        (ROOT / f"brand/logo/wordmark-{theme}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-40 -900 {w} 1130" role="img" aria-label="complydoc">'
            f"{mark(ink, 0, -860, 14.0625)}"
            f'<path fill="{ink}" transform="translate(1402.1 0)" d="{name}"/></svg>\n'
        )

    # GitHub's card, 1280 by 640: the lockup centred, the line under it.
    line, line_width = outline("Get document loading right.", 400, tracking=0)
    lockup = 214 + width * 0.12
    x0 = 640 - lockup / 2
    (ROOT / "brand/logo/social-preview.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 640" width="1280" height="640" role="img" aria-label="complydoc">\n'
        '  <rect width="1280" height="640" fill="#000000"/>\n'
        f"  {mark('#a3dcf1', round(x0, 1), 214, 2.1875)}\n"
        f'  <path fill="#e9e9e7" transform="translate({x0 + 214:.1f} 344) scale(0.12)" d="{name}"/>\n'
        f'  <path fill="#9aa0a6" transform="translate({640 - line_width * 0.018:.1f} 470) scale(0.036)" d="{line}"/>\n'
        "</svg>\n"
    )


if __name__ == "__main__":
    main()
