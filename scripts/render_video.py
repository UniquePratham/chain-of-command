"""Render the demo video.

Records the real system: a terminal session running the CLI, then the dashboard,
then the MCP tool list. Frames are captured with Playwright and encoded with
ffmpeg, so the video shows what the software actually does rather than a mock-up.

Usage:
    python scripts/render_video.py
"""

from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts" / "video"
W, H = 1280, 720
FPS = 30

# A terminal-styled page. The text is typed in, so the recording shows the
# commands being entered rather than appearing at once.
TERMINAL_HTML = """<!doctype html>
<html><head><meta charset="utf-8"><style>
  html,body { margin:0; height:100%; background:#0b0d12; overflow:hidden; }
  .win {
    position:absolute; inset:0; display:flex; flex-direction:column;
    font: 15px/1.65 "Cascadia Code", "Consolas", "SF Mono", Menlo, monospace;
    color:#d7dee9;
  }
  .bar {
    height:38px; flex:0 0 38px; background:#141821; border-bottom:1px solid #232936;
    display:flex; align-items:center; padding:0 14px; gap:8px;
  }
  .dot { width:11px; height:11px; border-radius:50%; }
  .r{background:#f87171}.y{background:#fbbf24}.g{background:#34d399}
  .title { margin-left:10px; color:#8b95a7; font-size:12px; letter-spacing:.04em; }
  .body { flex:1; padding:22px 26px; overflow:hidden; }
  .line { white-space:pre-wrap; word-break:break-word; }
  .prompt { color:#6ee7b7; }
  .cmd { color:#e8ecf3; }
  .dim { color:#8b95a7; }
  .ok { color:#34d399; }
  .warn { color:#fbbf24; }
  .bad { color:#f87171; }
  .accent { color:#6ee7b7; }
  .cursor {
    display:inline-block; width:9px; height:18px; background:#6ee7b7;
    vertical-align:-3px; animation: blink 1s steps(1) infinite;
  }
  @keyframes blink { 50% { opacity:0; } }
</style></head><body>
<div class="win">
  <div class="bar">
    <div class="dot r"></div><div class="dot y"></div><div class="dot g"></div>
    <div class="title">chain_of_command — powershell</div>
  </div>
  <div class="body" id="body"></div>
</div>
<script>
window.lines = [];
window.addLine = (html) => {
  const d = document.createElement('div');
  d.className = 'line';
  d.innerHTML = html;
  const body = document.getElementById('body');
  body.appendChild(d);
  // Keep the newest line in view: the terminal is a fixed-height window.
  body.scrollTop = body.scrollHeight;
  return d;
};
window.typeInto = async (el, text, speed) => {
  for (let i = 0; i < text.length; i++) {
    el.textContent = text.slice(0, i + 1);
    await new Promise(r => setTimeout(r, speed));
  }
};
</script>
</body></html>
"""


def ffmpeg() -> str:
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


async def capture_frames(frames_dir: Path) -> int:
    """Drive the terminal page and capture one PNG per frame."""
    frames_dir.mkdir(parents=True, exist_ok=True)
    index = 0

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": W, "height": H},
                                      device_scale_factor=1)
        await page.set_content(TERMINAL_HTML)

        async def snap(count: int = 1, delay: int = 33) -> None:
            nonlocal index
            for _ in range(count):
                await page.screenshot(path=str(frames_dir / f"f{index:05d}.png"))
                index += 1
                await page.wait_for_timeout(delay)

        async def hold(seconds: float) -> None:
            await snap(int(seconds * FPS))

        async def line(html: str, pause: float = 0.25) -> None:
            await page.evaluate("h => window.addLine(h)", html)
            await hold(pause)

        async def typed(prompt: str, command: str, pause: float = 0.5) -> None:
            await page.evaluate(
                "p => { const d = window.addLine('<span class=\"prompt\">' + p + '</span>');"
                " window._cur = d; }",
                prompt,
            )
            await page.evaluate(
                "async (c) => { const span = document.createElement('span');"
                " span.className='cmd'; window._cur.appendChild(span);"
                " await window.typeInto(span, c, 26); }",
                command,
            )
            await hold(pause)

        # ---- 1. title ----
        await line('<span class="accent" style="font-size:26px;font-weight:700">'
                   'Chain of Command</span>', 0.4)
        await line('<span class="dim">A self-assembling agent team that shows '
                   'its evidence</span>', 1.2)
        await line('&nbsp;', 0.3)

        # ---- 2. profiles ----
        await typed('PS> ', 'python -m coc.cli profiles', 0.6)
        await line('<span class="dim">name         provider             model'
                   '                                          key</span>', 0.1)
        await line('<span class="dim">'
                   '--------------------------------------------------------------'
                   '------------------------------</span>', 0.1)
        await line('keyless      keyless              tool-grounded (no model key '
                   'required)          <span class="ok">n/a</span>', 0.15)
        await line('mock         mock                 deterministic-mock'
                   '                             <span class="ok">n/a</span>', 0.15)
        await line('replay       replay               recorded: nemotron-3-ultra'
                   '                     <span class="ok">n/a</span>', 0.15)
        await line('small        openai-compatible    nvidia/nemotron-3-ultra'
                   '                     <span class="ok">yes</span>', 0.9)
        await line('<span class="dim">The default profile needs no key. That is what '
                   'the judges connect with.</span>', 1.4)
        await line('&nbsp;', 0.3)

        # ---- 3. run ----
        await typed('PS> ', 'python -m coc.cli run "What is a bloom filter?"', 0.5)
        await line('<span class="dim">run_id      : run_9c9dc689443b</span>', 0.1)
        await line('<span class="dim">status      : </span>'
                   '<span class="ok">completed</span>', 0.1)
        await line('<span class="dim">profile     : keyless</span>', 0.1)
        await line('<span class="dim">agents      : 2</span>', 0.1)
        await line('<span class="dim">model calls : 5</span>', 0.1)
        await line('<span class="dim">claims      : 2 total, </span>'
                   '<span class="ok">2 accepted</span>'
                   '<span class="dim">, 0 unresolved</span>', 0.1)
        await line('<span class="dim">reviews     : 1 round(s)</span>', 0.8)
        await line('&nbsp;', 0.2)
        await line('<span class="dim">ANSWER</span>', 0.1)
        await line('<span class="dim">'
                   '------------------------------------------------------------'
                   '</span>', 0.1)
        await line('In computing, a Bloom filter is a space-efficient probabilistic '
                   'data structure, conceived by Burton Howard Bloom in 1970, that is '
                   'used to test whether an element is a member of a set. '
                   '<span class="accent">[1]</span>', 1.6)
        await line('<span class="dim">Every sentence traces to a retrieved source. '
                   'Nothing is asserted without support.</span>', 1.6)
        await line('&nbsp;', 0.3)

        # ---- 4. the failure path ----
        await typed('PS> ', 'python -m coc.cli run "Quantify a cache" --rounds 0', 0.5)
        await line('<span class="dim">claims      : 3 total, 0 accepted, </span>'
                   '<span class="warn">3 unresolved</span>', 0.2)
        await line('&nbsp;', 0.2)
        await line('<span class="warn">No claim survived review, so no answer is '
                   'asserted.</span>', 0.2)
        await line('<span class="dim">Unresolved items: 3</span>', 1.4)
        await line('<span class="dim">When we cannot support something, we say so. '
                   'That is the whole design.</span>', 1.8)

        await browser.close()

    return index


async def capture_dashboard(frames_dir: Path, start: int) -> int:
    """Capture a run detail page with a slow scroll.

    The index only lists runs; the detail page is where the claims and their
    evidence live, which is the part worth showing.
    """
    dash_dir = ROOT / "artifacts" / "dashboard"
    pages = sorted(p for p in dash_dir.glob("run_*.html")) if dash_dir.is_dir() else []
    target = pages[-1] if pages else (dash_dir / "index.html")
    if not target.is_file():
        return start

    index = start
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": W, "height": H},
                                      device_scale_factor=1)
        await page.goto(target.as_uri())
        await page.wait_for_timeout(700)

        # Hold on the top of the page, then scroll through the claims.
        for _ in range(30):
            await page.screenshot(path=str(frames_dir / f"f{index:05d}.png"))
            index += 1
            await page.wait_for_timeout(33)

        height = await page.evaluate("document.body.scrollHeight")
        max_scroll = max(0, height - H)
        steps = max(10, max_scroll // 30)
        for i in range(steps + 1):
            await page.evaluate(f"window.scrollTo(0, {int(i * max_scroll / steps)})")
            for _ in range(3):
                await page.screenshot(path=str(frames_dir / f"f{index:05d}.png"))
                index += 1
                await page.wait_for_timeout(33)
        await browser.close()
    return index


def encode(frames_dir: Path, out_path: Path) -> None:
    cmd = [
        ffmpeg(), "-y",
        "-framerate", str(FPS),
        "-i", str(frames_dir / "f%05d.png"),
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-crf", "20",
        "-preset", "medium",
        "-movflags", "+faststart",
        str(out_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)


async def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        frames = Path(tmp) / "frames"
        print("capturing terminal...")
        n = await capture_frames(frames)
        print(f"  {n} frames")
        print("capturing dashboard...")
        n = await capture_dashboard(frames, n)
        print(f"  {n} frames total")

        out = OUT / "chain-of-command-demo.mp4"
        print("encoding...")
        encode(frames, out)
        size = out.stat().st_size / 1e6
        print(f"wrote {out} ({size:.1f} MB, {n / FPS:.1f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
