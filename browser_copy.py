import argparse
from pathlib import Path
from typing import Literal

from playwright.sync_api import sync_playwright


WaitUntil = Literal["commit", "domcontentloaded", "load", "networkidle"]


def copy_visible_text(
    url: str,
    *,
    headless: bool = True,
    wait_until: WaitUntil = "networkidle",
) -> str:
    """Open a real browser to a URL and return the page's visible text.

    This is similar to selecting all and copying in a browser.
    """

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        try:
            page = browser.new_page()
            page.goto(url, wait_until=wait_until)
            return page.evaluate("() => document.body ? document.body.innerText : ''")
        finally:
            browser.close()


def save_visible_text(
    url: str,
    out_path: str | Path,
    *,
    headless: bool = True,
    wait_until: WaitUntil = "networkidle",
    encoding: str = "utf-8",
) -> Path:
    """Fetch visible text from `url` and write it to `out_path`."""

    out_file = Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    text = copy_visible_text(url, headless=headless, wait_until=wait_until)
    out_file.write_text(text, encoding=encoding)
    return out_file


def main() -> int:
    parser = argparse.ArgumentParser(
        description=("Open a real browser to a URL and save the visible page text.")
    )
    parser.add_argument("--url", required=True, help="The URL to open")
    parser.add_argument(
        "--out",
        required=True,
        help="Output file path to write the visible text to",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run without showing the browser window",
    )

    args = parser.parse_args()

    out_path = save_visible_text(args.url, args.out, headless=args.headless)
    print(str(out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
