#!/usr/bin/env python3
"""Web captures of every main screen at several window sizes.

Runs the real API (sample PDF) and the built Flutter web app in headless
Chrome. These are web captures, not device screenshots.

Usage: flutter build web --release --no-wasm-dry-run
       python scripts/capture_responsive.py --out /tmp/resp
"""

import argparse
import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(Path(__file__).parent))

from playwright.async_api import async_playwright  # noqa: E402

from capture_screenshots import (  # noqa: E402
    GIBBERISH, Q_EN, button, free_port, launch_browser, wait_port,
)
from rca.sample import create_sample_pdf  # noqa: E402

SIZES = {
    "360x640": (360, 640, 2),
    "390x844": (390, 844, 2),
    "430x932": (430, 932, 2),
    "768x1024": (768, 1024, 1),
    "1024x768": (1024, 768, 1),
    "1440x900": (1440, 900, 1),
}


async def open_app(browser, url, w, h, scale):
    page = await browser.new_page(
        viewport={"width": w, "height": h}, device_scale_factor=scale
    )
    await page.goto(url, wait_until="networkidle")
    await page.wait_for_selector("flt-glass-pane, flutter-view", timeout=60000)
    await page.wait_for_timeout(3500)
    await page.evaluate(
        "() => { const el = document.querySelector("
        "'flt-semantics-placeholder'); if (el) el.click(); }"
    )
    await page.wait_for_timeout(1500)
    return page


async def ask(page, text):
    box = page.get_by_role("textbox", name="موضوع بحثك أو سؤالك")
    await box.fill(text)
    await (await button(page, "ابحث")).click()


async def run(url, out, sample):
    async with async_playwright() as pw:
        browser = await launch_browser(pw)
        # Empty state first, before anything is uploaded.
        for name, (w, h, sc) in SIZES.items():
            page = await open_app(browser, url, w, h, sc)
            await page.screenshot(path=str(out / f"{name}-1-empty-ar-light.png"))
            await page.close()
        page = await open_app(browser, url, 1280, 900, 1)
        async with page.expect_file_chooser(timeout=20000) as fc:
            await (await button(page, "رفع PDF")).click()
        await (await fc.value).set_files(str(sample))
        await button(page, "حذف المستند")
        await page.close()
        for name, (w, h, sc) in SIZES.items():
            page = await open_app(browser, url, w, h, sc)
            await ask(page, Q_EN)
            await button(page, "فتح الاقتباس")
            await page.wait_for_timeout(1500)
            await page.screenshot(path=str(out / f"{name}-2-results-ar-light.png"))
            await (await button(page, "الوضع الداكن")).click()
            await (await button(page, "English")).click()
            await page.wait_for_timeout(1200)
            await page.screenshot(path=str(out / f"{name}-3-results-en-dark.png"))
            await (await button(page, "Open quote")).click()
            await page.wait_for_timeout(1500)
            await page.screenshot(path=str(out / f"{name}-4-quote-en-dark.png"))
            await page.close()
            page = await open_app(browser, url, w, h, sc)
            await ask(page, GIBBERISH)
            await page.wait_for_timeout(3000)
            await page.screenshot(path=str(out / f"{name}-5-error-ar-light.png"))
            await page.close()
        await browser.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--web-dir", default=str(ROOT / "flutter_app" / "build" / "web"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="rca_resp_"))
    sample = tmp / "sample.pdf"
    create_sample_pdf(sample)
    web_port = free_port()
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), RCA_DATA_DIR=str(tmp / "data"), RCA_PREFER_ML="0")
    api = subprocess.Popen([sys.executable, "-m", "uvicorn", "rca.api:app", "--host", "127.0.0.1", "--port", "8000"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    web = subprocess.Popen([sys.executable, "-m", "http.server", str(web_port), "--bind", "127.0.0.1", "--directory", a.web_dir], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not wait_port(8000) or not wait_port(web_port):
            sys.exit("servers did not start")
        asyncio.run(run(f"http://127.0.0.1:{web_port}", out, sample))
        print(f"captures saved to {out}")
    finally:
        api.terminate()
        web.terminate()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
