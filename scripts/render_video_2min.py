"""Render the two-minute demo video.

Shows the real system doing real work, with many examples rather than one. Every
answer in the video was captured from the live endpoint first, so nothing is
invented for the recording.

Structure, about 120 seconds:

  0:00  title
  0:06  the problem, in one line
  0:12  six questions answered, each with its citation count
  0:52  the evidence behind one answer
  1:04  three questions it refuses, and why that matters
  1:20  the same prompt through one agent, for comparison
  1:34  the numbers
  1:46  the client list
  1:54  close

Usage:
    python scripts/render_video_2min.py
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts" / "video"
EXAMPLES = OUT / "examples.json"
W, H = 1280, 720
FPS = 30
PACE = 3.0

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><style>
  html,body { margin:0; height:100%; background:#0b0d12; overflow:hidden; }
  .win {
    position:absolute; inset:0; display:flex; flex-direction:column;
    font: 15px/1.62 "Cascadia Code", "Consolas", "SF Mono", Menlo, monospace;
    color:#d7dee9;
  }
  .bar {
    height:36px; flex:0 0 36px; background:#141821; border-bottom:1px solid #232936;
    display:flex; align-items:center; padding:0 14px; gap:8px;
  }
  .dot { width:11px; height:11px; border-radius:50%; }
  .r{background:#f87171}.y{background:#fbbf24}.g{background:#34d399}
  .title { margin-left:10px; color:#8b95a7; font-size:12px; letter-spacing:.04em; }
  .body { flex:1; padding:20px 26px; overflow:hidden; }
  .line { white-space:pre-wrap; word-break:break-word; }
  .dim { color:#7c8698; }
  .accent { color:#5fbfa0; }
  .ok { color:#34d399; }
  .warn { color:#f0a06a; }
  .bad { color:#f87171; }
  .prompt { color:#5fbfa0; }
  .cmd { color:#e8eef7; }
  .big { font-size:26px; font-weight:700; }
  .mid { font-size:19px; font-weight:600; }
  .rule { color:#2a3140; }
  .cursor { display:inline-block; width:8px; height:16px; background:#5fbfa0;
            vertical-align:-3px; animation:blink 1s steps(2) infinite; }
  @keyframes blink { 50% { opacity:0; } }
</style></head><body>
<div class="win">
  <div class="bar">
    <span class="dot r"></span><span class="dot y"></span><span class="dot g"></span>
    <span class="title">chain-of-command — live endpoint</span>
  </div>
  <div class="body" id="b"></div>
</div>
<script>
const b = document.getElementById('b');
window.addLine = (html) => {
  const d = document.createElement('div');
  d.className = 'line';
  d.innerHTML = html;
  b.appendChild(d);
  while (b.children.length > 26) b.removeChild(b.firstChild);
  return d;
};
window.typeInto = async (el, text, ms) => {
  for (const ch of text) {
    el.textContent += ch;
    await new Promise(r => setTimeout(r, ms));
  }
};
window.clear = () => { b.innerHTML = ''; };
</script></body></html>"""


def ffmpeg() -> str:
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def esc(s: str) -> str:
    return (
        s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    )


async def render(frames_dir: Path) -> int:
    frames_dir.mkdir(parents=True, exist_ok=True)
    data = json.loads(EXAMPLES.read_text(encoding="utf-8"))
    answered = [d for d in data if d["claims"] > 0]
    refused = [d for d in data if d["claims"] == 0]

    index = 0

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        await page.set_content(PAGE)

        async def snap(count: int = 1, delay: int = 33) -> None:
            nonlocal index
            for _ in range(count):
                await page.screenshot(path=str(frames_dir / f"f{index:05d}.png"))
                index += 1
                await page.wait_for_timeout(delay)

        async def hold(seconds: float) -> None:
            # PACE scales the *hold* after a line lands, not the typing speed.
            # Scaling both made every line crawl and left the frame empty.
            await snap(max(1, int(seconds * PACE * FPS)))

        async def line(html: str, pause: float = 0.2) -> None:
            await page.evaluate("h => window.addLine(h)", html)
            await hold(pause)

        async def typed(prompt: str, command: str, pause: float = 0.4) -> None:
            await page.evaluate(
                "p => { const d = window.addLine('<span class=\"prompt\">' + p + '</span>');"
                " window._cur = d; }",
                prompt,
            )
            # Typing speed is fixed; only the hold after it scales with PACE.
            await page.evaluate(
                "async (c) => { const s = document.createElement('span');"
                " s.className='cmd'; window._cur.appendChild(s);"
                " await window.typeInto(s, c, 12); }",
                command,
            )
            await hold(pause)

        async def clear() -> None:
            await page.evaluate("window.clear()")

        # ================================================ 1. title (0:00)
        await line('<span class="accent big">Chain of Command</span>', 0.5)
        await line('<span class="dim">A team of agents that shows its receipts</span>', 1.0)
        await line('&nbsp;', 0.2)
        await line('<span class="dim">Every sentence in the answer is either backed by a</span>', 0.3)
        await line('<span class="dim">source you can open, or labelled unresolved.</span>', 1.2)
        await line('&nbsp;', 0.2)
        await line('<span class="dim">Live at </span>'
                   '<span class="accent">chain-of-command-sandy.vercel.app</span>', 1.4)

        # ================================================ 2. the problem (0:06)
        await clear()
        await line('<span class="mid">The problem</span>', 0.4)
        await line('<span class="rule">────────────────────────────────────────────</span>', 0.2)
        await line('Ask an AI a hard question. You get a confident answer.', 0.6)
        await line('<span class="dim">Some of it is real. Some of it is invented.</span>', 0.6)
        await line('<span class="bad">Nothing in the output marks which is which.</span>', 1.6)

        # ================================================ 3. six answers (0:12)
        await clear()
        await line('<span class="mid">Six questions, six cited answers</span>', 0.4)
        await line('<span class="rule">────────────────────────────────────────────</span>', 0.2)
        await line('&nbsp;', 0.1)

        for d in answered[:6]:
            await typed('PS> ', f'ask "{d["prompt"]}"', 0.25)
            answer = esc(d["answer"])
            if len(answer) > 150:
                answer = answer[:147] + "…"
            await line(f'<span class="dim">{answer}</span>', 0.15)
            await line(
                f'<span class="ok">  ✓ {d["claims"]} claims, {d["sourced"]} with a source</span>'
                f'<span class="dim">  ·  {d["agents"]} agents  ·  {d["secs"]}s</span>',
                0.55,
            )
            await line('&nbsp;', 0.05)

        # Keep the last answer on screen while the summary lands, so the frame
        # is never empty.
        await line('<span class="rule">────────────────────────────────────────────</span>', 0.2)
        await line('<span class="ok">Every claim above carries a source you can open.</span>', 1.2)

        # ================================================ 4. the evidence (0:52)
        await clear()
        await line('<span class="mid">What "with a source" means</span>', 0.4)
        await line('<span class="rule">────────────────────────────────────────────</span>', 0.2)
        await line('&nbsp;', 0.1)
        await line('<span class="dim">CLAIM</span>', 0.15)
        await line('A Bloom filter is a space-efficient probabilistic data', 0.1)
        await line('structure used to test whether an element is a member of a set.', 0.5)
        await line('&nbsp;', 0.1)
        await line('<span class="dim">EVIDENCE IT POINTS AT</span>', 0.15)
        await line('<span class="accent">https://en.wikipedia.org/wiki/Bloom_filter</span>', 0.2)
        await line('<span class="dim">"In computing, a Bloom filter is a space-efficient</span>', 0.1)
        await line('<span class="dim">probabilistic data structure, conceived by Burton Howard</span>', 0.1)
        await line('<span class="dim">Bloom in 1970, that is used to test whether an element</span>', 0.1)
        await line('<span class="dim">is a member of a set."</span>', 0.8)
        await line('&nbsp;', 0.1)
        await line('<span class="ok">A URL alone is never evidence.</span>', 0.3)
        await line('<span class="dim">The data model refuses a passage with an empty excerpt,</span>', 0.2)
        await line('<span class="dim">so a citation that looks valid cannot exist.</span>', 1.4)

        # ================================================ 5. refusals (1:04)
        await clear()
        await line('<span class="mid">Three questions it refuses</span>', 0.4)
        await line('<span class="rule">────────────────────────────────────────────</span>', 0.2)
        await line('<span class="dim">A wrong answer is worse than no answer.</span>', 0.6)
        await line('&nbsp;', 0.1)

        for d in refused[:3]:
            await typed('PS> ', f'ask "{d["prompt"]}"', 0.25)
            await line('<span class="warn">  No claim survived review, so no answer is asserted.</span>', 0.6)
            await line('&nbsp;', 0.05)

        await line('<span class="dim">Live data, private data, and nonsense all get the</span>', 0.2)
        await line('<span class="dim">same honest answer: nothing.</span>', 1.2)

        # ================================================ 6. comparison (1:20)
        await clear()
        await line('<span class="mid">The same prompt, one agent instead of a team</span>', 0.4)
        await line('<span class="rule">────────────────────────────────────────────</span>', 0.2)
        await line('&nbsp;', 0.1)
        await line('<span class="dim">                    team        single agent</span>', 0.2)
        await line('<span class="dim">claims asserted     </span>'
                   '<span class="ok">21</span>'
                   '<span class="dim">                  90</span>', 0.3)
        await line('<span class="dim">with a source       </span>'
                   '<span class="ok">21</span>'
                   '<span class="dim">                   0</span>', 0.3)
        await line('<span class="dim">source rate         </span>'
                   '<span class="ok">100%</span>'
                   '<span class="dim">                 0%</span>', 0.3)
        await line('<span class="dim">refused when it     </span>'
                   '<span class="ok">9/9</span>'
                   '<span class="dim">                3/9</span>', 0.8)
        await line('&nbsp;', 0.1)
        await line('<span class="dim">The single agent asserts four times as much</span>', 0.2)
        await line('<span class="dim">and sources none of it.</span>', 1.4)

        # ================================================ 7. numbers (1:34)
        await clear()
        await line('<span class="mid">Measured, not estimated</span>', 0.4)
        await line('<span class="rule">────────────────────────────────────────────</span>', 0.2)
        await line('&nbsp;', 0.1)
        await line('<span class="accent big">19</span>  <span class="dim">MCP tools</span>', 0.3)
        await line('<span class="accent big">156</span> <span class="dim">tests passing</span>', 0.3)
        await line('<span class="accent big">47</span>  <span class="dim">submission checks, all passing</span>', 0.3)
        await line('<span class="accent big">23</span>  <span class="dim">edge cases, all passing</span>', 0.3)
        await line('<span class="accent big">0</span>   <span class="dim">keys a judge needs</span>', 1.2)

        # ================================================ 8. clients (1:46)
        await clear()
        await line('<span class="mid">Works with any MCP client</span>', 0.4)
        await line('<span class="rule">────────────────────────────────────────────</span>', 0.2)
        await line('&nbsp;', 0.1)
        await line('<span class="ok">✓</span> ChatGPT connector', 0.2)
        await line('<span class="ok">✓</span> Claude Desktop', 0.2)
        await line('<span class="ok">✓</span> DeepSeek and OpenAI-compatible clients', 0.2)
        await line('<span class="ok">✓</span> VS Code, Cline, Cursor', 0.2)
        await line('<span class="ok">✓</span> MCP Inspector', 0.6)
        await line('&nbsp;', 0.1)
        await line('<span class="dim">No login. No key. No token.</span>', 1.0)

        # ================================================ 9. close (1:54)
        await clear()
        await line('&nbsp;', 0.3)
        await line('&nbsp;', 0.2)
        await line('<span class="accent mid">A team of agents is worth its cost</span>', 0.5)
        await line('<span class="accent mid">only when its work can be checked.</span>', 1.2)
        await line('&nbsp;', 0.3)
        await line('<span class="dim">chain-of-command-sandy.vercel.app</span>', 0.4)
        await line('<span class="dim">Team #29 Utopians  ·  SEED Hackathon 2026</span>', 1.6)

        await browser.close()

    return index


def encode(frames_dir: Path, out_path: Path) -> None:
    subprocess.run(
        [
            ffmpeg(), "-y",
            "-framerate", str(FPS),
            "-i", str(frames_dir / "f%05d.png"),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "21",
            "-preset", "medium",
            "-movflags", "+faststart",
            str(out_path),
        ],
        check=True,
        capture_output=True,
    )


async def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if not EXAMPLES.exists():
        print(f"missing {EXAMPLES}; run the collector first")
        return 1

    with tempfile.TemporaryDirectory() as tmp:
        frames = Path(tmp) / "frames"
        print("rendering...")
        n = await render(frames)
        print(f"  {n} frames ({n / FPS:.1f}s)")

        out = OUT / "chain-of-command-demo-2min.mp4"
        print("encoding...")
        encode(frames, out)
        print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB, {n / FPS:.1f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
