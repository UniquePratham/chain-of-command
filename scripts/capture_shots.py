"""Capture clean product screenshots for the deck and the video."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts" / "shots"


async def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    dash_dir = ROOT / "artifacts" / "dashboard"
    pages = sorted(dash_dir.glob("run_*.html")) if dash_dir.is_dir() else []
    if not pages:
        print("no dashboard pages; run `python -m coc.cli dashboard` first")
        return 1

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1400, "height": 1000},
                                      device_scale_factor=2)

        # Full run page, top portion: stats, answer, first claims.
        await page.goto(pages[-1].as_uri())
        await page.wait_for_timeout(600)
        await page.screenshot(path=str(OUT / "dashboard-top.png"))

        # The claims section on its own, cropped to exactly two complete claims.
        claims = await page.query_selector("h2:has-text('Claims')")
        cards = await page.query_selector_all(".claim")
        if claims and len(cards) >= 2:
            head = await claims.bounding_box()
            second = await cards[1].bounding_box()
            if head and second:
                top = head["y"] - 12
                bottom = second["y"] + second["height"] + 14
                await page.screenshot(
                    path=str(OUT / "dashboard-claims.png"),
                    clip={"x": 60, "y": top, "width": 1280, "height": bottom - top},
                )

        await browser.close()
    print(f"wrote screenshots to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
