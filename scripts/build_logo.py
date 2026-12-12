#!/usr/bin/env python3
"""Build the Chain of Command logo set from the generated mark.

The mark is `assets/logo/gen-01.png`: two stacked bars joined by a green spine.
The spine is the chain link — the claim above, the evidence below, and the link
that binds them. It is the same motif the deck and the web page use.

This script trims the generated image, then derives every size and variant from
that one source, so nothing can drift:

  logo-mark.png / .svg      the mark, transparent
  logo-mark-dark.png        the mark, for dark backgrounds
  logo-lockup.png / .svg    mark + wordmark
  logo-lockup-dark.png      the same, for dark backgrounds
  logo-512.png              square, for avatars
  favicon-32.png            small
  favicon.ico               multi-size
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "logo"
SRC = OUT / "gen-01.png"

INK = (16, 19, 24)
ACCENT = (26, 107, 88)
PAPER = (251, 250, 247)
QUIET = (138, 144, 153)


def trim(im: Image.Image, pad_ratio: float = 0.06) -> Image.Image:
    """Crop to the artwork, clear the white ground, then add an even margin.

    The generated mark sits on a white canvas. Cropping alone keeps that white,
    which becomes a visible box on a dark page. Near-white pixels are cleared to
    transparent here, so every derived asset works on any background.
    """
    im = im.convert("RGBA")
    px = im.load()
    w, h = im.size

    # Clear the white ground first, so the trim below finds only the mark.
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a > 8 and r > 238 and g > 238 and b > 238:
                px[x, y] = (0, 0, 0, 0)

    minx, miny, maxx, maxy = w, h, 0, 0
    for y in range(h):
        for x in range(w):
            if px[x, y][3] > 8:
                if x < minx:
                    minx = x
                if y < miny:
                    miny = y
                if x > maxx:
                    maxx = x
                if y > maxy:
                    maxy = y
    if maxx <= minx or maxy <= miny:
        return im
    box = im.crop((minx, miny, maxx + 1, maxy + 1))

    # Square it, then pad.
    side = max(box.size)
    pad = int(side * pad_ratio)
    canvas = Image.new("RGBA", (side + pad * 2, side + pad * 2), (0, 0, 0, 0))
    canvas.paste(box, ((canvas.width - box.width) // 2, (canvas.height - box.height) // 2))
    return canvas


def on_ground(mark: Image.Image, colour: tuple[int, int, int], size: int) -> Image.Image:
    """Place the mark on a solid ground, scaled to `size`."""
    ground = Image.new("RGBA", (size, size), colour + (255,))
    inner = int(size * 0.78)
    scaled = mark.resize((inner, inner), Image.LANCZOS)
    ground.paste(scaled, ((size - inner) // 2, (size - inner) // 2), scaled)
    return ground


def recolour(mark: Image.Image, ink: tuple[int, int, int], accent: tuple[int, int, int]) -> Image.Image:
    """Swap the near-black for `ink` and the green for `accent`, and drop white.

    The generated mark sits on a white ground. Left in, that ground becomes a
    white box on a dark page, which is exactly what a dark-mode README shows.
    Near-white pixels are made transparent so the mark works on any background.
    """
    out = mark.copy()
    px = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = px[x, y]
            if a < 8:
                continue
            # White ground -> transparent.
            if r > 238 and g > 238 and b > 238:
                px[x, y] = (0, 0, 0, 0)
                continue
            # green: g clearly above r and b
            if g > r + 25 and g > b + 15:
                px[x, y] = accent + (a,)
            elif r < 90 and g < 90 and b < 90:
                px[x, y] = ink + (a,)
    return out


def lockup(mark: Image.Image, dark: bool, height: int = 160) -> Image.Image:
    """Mark plus wordmark, horizontal."""
    ink = PAPER if dark else INK
    sub = (155, 155, 168) if dark else QUIET
    accent = (95, 191, 160) if dark else ACCENT

    m = recolour(mark, ink, accent)
    mark_h = height
    m = m.resize((mark_h, mark_h), Image.LANCZOS)

    # Measure the text so the canvas fits it.
    try:
        title_font = ImageFont.truetype("C:/Windows/Fonts/georgiab.ttf", int(height * 0.42))
        sub_font = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", int(height * 0.15))
    except Exception:
        title_font = ImageFont.load_default()
        sub_font = ImageFont.load_default()

    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    tw = probe.textbbox((0, 0), "Chain of Command", font=title_font)[2]
    sw = probe.textbbox((0, 0), "EVIDENCE-BACKED AGENTS", font=sub_font)[2]

    gap = int(height * 0.22)
    width = mark_h + gap + max(tw, sw) + int(height * 0.2)
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    canvas.paste(m, (0, 0), m)

    d = ImageDraw.Draw(canvas)
    tx = mark_h + gap
    d.text((tx, int(height * 0.16)), "Chain of Command", font=title_font, fill=ink + (255,))
    d.text((tx, int(height * 0.66)), "EVIDENCE-BACKED AGENTS", font=sub_font, fill=sub + (255,))
    return canvas


def main() -> int:
    if not SRC.exists():
        raise SystemExit(f"missing source mark: {SRC}")

    mark = trim(Image.open(SRC))
    mark.save(OUT / "logo-mark.png")

    # Dark-background variant: light ink, brighter green.
    recolour(mark, PAPER, (95, 191, 160)).save(OUT / "logo-mark-dark.png")

    # Square avatars.
    mark.resize((512, 512), Image.LANCZOS).save(OUT / "logo-512.png")
    mark.resize((32, 32), Image.LANCZOS).save(OUT / "favicon-32.png")
    on_ground(mark, PAPER, 512).save(OUT / "logo-512-paper.png")

    # Lockups.
    lockup(mark, dark=False).save(OUT / "logo-lockup.png")
    lockup(mark, dark=True).save(OUT / "logo-lockup-dark.png")

    # Multi-size .ico
    mark.resize((256, 256), Image.LANCZOS).save(
        OUT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128)]
    )

    for f in sorted(OUT.glob("logo-*")) + sorted(OUT.glob("favicon*")):
        print(f"  {f.name:26s} {f.stat().st_size:>8,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
