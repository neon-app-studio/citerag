"""Record docs/demo.gif from the running app (make app) with Playwright + ffmpeg.

Usage: python scripts/record_demo.py [--url http://localhost:8501]
Answers come from the on-disk LLM cache when the questions were already asked, so this costs nothing.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FRAMES = ROOT / "docs" / "demo_frames"
QUESTIONS = ["How many times should I forgive someone who keeps wronging me?",
             "What does the Bible say about Bitcoin?"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8501")
    args = ap.parse_args()
    shutil.rmtree(FRAMES, ignore_errors=True)
    FRAMES.mkdir(parents=True)
    shots: list[tuple[Path, float]] = []

    def snap(page, secs: float) -> None:
        p = FRAMES / f"f{len(shots):04d}.png"
        page.screenshot(path=str(p))
        shots.append((p, secs))

    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception:  # no bundled browser: fall back to an installed Google Chrome
            browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1200, "height": 860})
        page.goto(args.url)
        page.get_by_text("Ask the KJV").wait_for(timeout=120_000)
        page.wait_for_timeout(1500)
        snap(page, 1.5)
        for q in QUESTIONS:
            box = page.get_by_label("Question")
            box.fill("")
            for i in range(0, len(q), 6):
                box.type(q[i:i + 6], delay=20)
                snap(page, 0.12)
            box.press("Enter")
            page.wait_for_timeout(400)
            snap(page, 0.6)
            page.get_by_text("Retrieved passages").or_(page.get_by_text("reason:")).first.wait_for(timeout=60_000)
            page.wait_for_timeout(1200)
            snap(page, 3.5)
            page.mouse.wheel(0, 520)
            page.wait_for_timeout(600)
            snap(page, 3.0)
            page.mouse.wheel(0, -2000)
            page.wait_for_timeout(300)
        browser.close()

    concat = FRAMES / "list.txt"
    concat.write_text("".join(f"file '{p.name}'\nduration {d}\n" for p, d in shots)
                      + f"file '{shots[-1][0].name}'\n")
    out = ROOT / "docs" / "demo.gif"
    vf = "fps=8,scale=900:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];[b][p]paletteuse=dither=bayer"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat),
                    "-vf", vf, str(out)], check=True)
    print(out, f"{out.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
