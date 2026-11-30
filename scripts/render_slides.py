"""Render the slide deck to PNGs and a PDF.

Also captures a short motion strip: a few frames mid-transition, so the
animation can be checked rather than assumed.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / "slides" / "index.html"
OUT = ROOT / "artifacts" / "slides"
MOTION = ROOT / "artifacts" / "motion"


async def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    MOTION.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 720},
                                      device_scale_factor=2)
        await page.goto(DECK.as_uri())
        await page.wait_for_timeout(2600)

        total = await page.evaluate("Reveal.getTotalSlides()")
        print(f"slides: {total}")

        for i in range(total):
            await page.evaluate(f"Reveal.slide({i})")
            await page.wait_for_timeout(900)
            # Reveal every fragment so the capture is the finished state.
            await page.evaluate(
                "() => { const s = Reveal.getCurrentSlide();"
                " s.querySelectorAll('.fragment').forEach(f => f.classList.add('visible'));"
                " s.querySelectorAll('.stagger').forEach(f => f.classList.add('visible')); }"
            )
            await page.wait_for_timeout(900)
            path = OUT / f"slide-{i+1:02d}.png"
            await page.screenshot(path=str(path))
            print(f"  wrote {path.name}")

        await page.pdf(
            path=str(OUT / "chain-of-command-deck.pdf"),
            width="1280px", height="720px", print_background=True,
        )
        print("  wrote chain-of-command-deck.pdf")

        # ---- motion strip: capture the transition into slide 3 ----
        await page.evaluate("Reveal.slide(1)")
        await page.wait_for_timeout(700)
        await page.evaluate("Reveal.next()")
        for n in range(6):
            await page.screenshot(path=str(MOTION / f"transition-{n:02d}.png"))
            await page.wait_for_timeout(90)
        print("  wrote motion strip")

        await browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
