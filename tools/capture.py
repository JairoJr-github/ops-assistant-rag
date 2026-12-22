"""Screenshots + screen recording of the running assistant.

  pip install playwright && playwright install chromium
  python tools/capture.py --url http://localhost:8088 --out docs/img
"""
import argparse
import glob
import subprocess
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument("--url", default="http://localhost:8088")
ap.add_argument("--out", default="docs/img")
ap.add_argument("--speed", type=float, default=3.0, help="GIF playback speed (waiting for CPU-only answers is slow)")
args = ap.parse_args()
out = Path(args.out)
out.mkdir(parents=True, exist_ok=True)
vid = Path(tempfile.mkdtemp())


def ask(page, question, shot):
    page.fill("#q", "")
    page.type("#q", question, delay=35)
    page.click("#go")
    page.wait_for_function("!document.getElementById('go').disabled", timeout=600_000)
    page.wait_for_timeout(2500)
    page.screenshot(path=str(out / shot))


with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1366, "height": 820}, record_video_dir=str(vid),
                              record_video_size={"width": 1366, "height": 820})
    page = ctx.new_page()
    page.goto(args.url)
    page.wait_for_timeout(2000)
    ask(page, "orders-db primary is down, how do I fail over?", "answer.png")
    ask(page, "What is the payments gateway password?", "secret.png")
    ask(page, "How do I rotate the Kafka certificates?", "not-found.png")
    ctx.close()
    browser.close()

webm = glob.glob(str(vid / "*.webm"))[0]
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", webm, "-vf",
                f"setpts=PTS/{args.speed},fps=8,scale=1000:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=64[p];[b][p]paletteuse",
                str(out / "demo.gif")], check=True)
print("captured", sorted(x.name for x in out.iterdir()))
