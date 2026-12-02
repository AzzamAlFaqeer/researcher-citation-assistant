#!/usr/bin/env python3
"""Capture real screenshots of the Flutter web app running against the API.

Starts the API with a temporary data dir, serves the built web app, drives
the UI with Playwright (upload, ask in English and Arabic, polite errors),
and saves PNGs to docs/screenshots/ (or --out).

Usage:
    flutter build web --release --no-wasm-dry-run
    pip install playwright && playwright install chromium   # once
    python scripts/capture_screenshots.py [--out docs/screenshots]

The script uses the system Chrome when present, otherwise Playwright's
chromium. It regenerates the sample PDF, so no external data is needed.
"""

import argparse
import asyncio
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from playwright.async_api import async_playwright  # noqa: E402

from rca.sample import create_sample_pdf  # noqa: E402

Q_EN = "How does sleep affect memory consolidation?"
Q_AR = "دور الترجمة في نقل المعرفة بين الحضارات"
GIBBERISH = "زقزقزق ظظظظ خخخخ سؤال بلا معنى تماماً"


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_port(port, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) == 0:
                return True
        time.sleep(0.3)
    return False


async def host_text(page):
    return await page.evaluate(
        "() => { const h = document.querySelector('flt-semantics-host');"
        " return h ? h.innerText : ''; }"
    )


async def launch_browser(pw):
    try:
        return await pw.chromium.launch(
            channel="chrome", headless=True, args=["--no-sandbox"]
        )
    except Exception:
        return await pw.chromium.launch(headless=True, args=["--no-sandbox"])


async def capture(web_url, out):
    async with async_playwright() as pw:
        browser = await launch_browser(pw)
        page = await browser.new_page(viewport={"width": 1280, "height": 1100})
        await page.goto(web_url, wait_until="networkidle")
        await page.wait_for_selector("flt-glass-pane, flutter-view", timeout=60000)
        await page.wait_for_timeout(5000)
        await page.evaluate(
            "() => { const el = document.querySelector("
            "'flt-semantics-placeholder'); if (el) el.click(); }"
        )
        await page.wait_for_timeout(2000)
        await page.screenshot(path=str(out / "01-home.png"))

        async with page.expect_file_chooser(timeout=20000) as fc_info:
            await page.get_by_role("button", name="رفع PDF").click()
        await (await fc_info.value).set_files(str(out / ".sample.pdf"))
        await page.get_by_text("1 مستند").wait_for(timeout=60000)
        await page.screenshot(path=str(out / "02-uploaded.png"))

        box = page.get_by_role("textbox", name="موضوع بحثك أو سؤالك")
        await box.fill(Q_EN)
        await page.get_by_role("button", name="ابحث").click()
        await page.get_by_text("الاقتباسات").wait_for(timeout=60000)
        await page.wait_for_timeout(1500)
        await page.screenshot(path=str(out / "03-results-en.png"))
        await page.get_by_text("المراجع (APA)").scroll_into_view_if_needed()
        await page.wait_for_timeout(800)
        await page.screenshot(path=str(out / "04-apa-en.png"))

        await box.fill(Q_AR)
        await page.get_by_role("button", name="ابحث").click()
        await page.wait_for_timeout(1000)
        await page.get_by_role("button", name="ابحث").wait_for(timeout=60000)
        end = time.time() + 60
        while time.time() < end and "الاقتباسات" not in await host_text(page):
            await page.wait_for_timeout(500)
        await page.evaluate("() => window.scrollTo(0,0)")
        await page.wait_for_timeout(800)
        await page.screenshot(path=str(out / "05-results-ar.png"))

        await box.fill(GIBBERISH)
        await page.get_by_role("button", name="ابحث").click()
        end = time.time() + 60
        while time.time() < end and "نعتذر" not in await host_text(page):
            await page.wait_for_timeout(500)
        await page.screenshot(path=str(out / "06-error-noresults.png"))
        await browser.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "screenshots"))
    ap.add_argument("--web-dir", default=str(ROOT / "flutter_app" / "build" / "web"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if not (Path(args.web_dir) / "index.html").exists():
        sys.exit(f"web build not found at {args.web_dir}; run flutter build web first")

    create_sample_pdf(out / ".sample.pdf")

    # The web build calls the API at http://localhost:8000 by default.
    api_port, web_port = 8000, free_port()
    data_dir = tempfile.mkdtemp(prefix="rca_shots_")
    env = dict(
        os.environ,
        PYTHONPATH=str(ROOT / "src"),
        RCA_DATA_DIR=data_dir,
        RCA_PREFER_ML="0",
    )
    api = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "rca.api:app",
         "--host", "127.0.0.1", "--port", str(api_port)],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    web = subprocess.Popen(
        [sys.executable, "-m", "http.server", str(web_port),
         "--bind", "127.0.0.1", "--directory", args.web_dir],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        if api.poll() is not None:
            sys.exit("API failed to start (is port 8000 already in use?)")
        if not wait_port(api_port) or not wait_port(web_port):
            sys.exit("servers did not start")
        asyncio.run(capture(f"http://127.0.0.1:{web_port}", out))
        print(f"screenshots saved to {out}")
    finally:
        api.terminate()
        web.terminate()
        shutil.rmtree(data_dir, ignore_errors=True)
        (out / ".sample.pdf").unlink(missing_ok=True)


if __name__ == "__main__":
    main()
