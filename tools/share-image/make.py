#!/usr/bin/env python3
"""Make the picture link previews show (og:image) and put its tags on the pages.

    python3 tools/share-image/make.py           # redraw if something changed, update the tags
    python3 tools/share-image/make.py --check   # fail if the picture or a tag is out of date

The words come from index.html, so a new headline or fact only needs a run of this.
layout.webp and transcript.webp are the app's own App Store screenshots (01-layout and
02-transcript in the app's repo): replace them when those screens change.
Support, privacy and terms share the homepage's picture.
"""
import hashlib, html, json, re, subprocess, sys, tempfile
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MADE, PICTURE = HERE / "made.json", ROOT / "media/share.jpg"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SITE = "https://videogramapp.com/"
PAGES = {"index.html": "", "support.html": "support.html", "privacy.html": "privacy.html", "terms.html": "terms.html"}
ALT = "Videogram on two iPhones: a pottery video with the person filming in a round bubble, and the transcript editor with filler words struck out"
START, END = "<!-- link preview: made by tools/share-image/make.py -->", "<!-- /link preview -->"


def find(rx, page, where):
    m = re.search(rx, page, re.S)
    if not m:
        sys.exit("%s: nothing matches %s" % (where, rx))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))).strip()


def words():
    page = (ROOT / "index.html").read_text("utf-8")
    name, title = find(r"<title>(.*?)</title>", page, "index.html").split(" — ", 1)
    return {"name": name, "title": title, "note": find(r'<p class="storenote">(.*?)</p>', page, "index.html")}


def stamp(d):
    h = hashlib.sha256(json.dumps(d, ensure_ascii=False, sort_keys=True).encode())
    for f in (HERE / "share-image.html", HERE / "layout.webp", HERE / "transcript.webp", ROOT / "logo.png"):
        h.update(f.read_bytes())
    return h.hexdigest()[:16]


def draw(d):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        big, small = Path(tmp) / "big.png", Path(tmp) / "small.png"
        for _ in range(4):   # headless Chrome sometimes dies as it starts
            r = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                                "--user-data-dir=%s/profile" % tmp, "--force-device-scale-factor=2", "--window-size=1200,630",
                                "--virtual-time-budget=3000", "--screenshot=%s" % big,
                                "file://%s#%s" % (HERE / "share-image.html", quote(json.dumps(d, ensure_ascii=False)))],
                               capture_output=True, timeout=60)
            if r.returncode == 0 and big.exists():
                break
        else:
            sys.exit("Chrome could not draw the picture")
        subprocess.run(["sips", "-z", "630", "1200", big, "--out", small], check=True, capture_output=True)
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "88", small, "--out", PICTURE], check=True, capture_output=True)


def tagged(name):
    """The page as it should be, with its preview tags right after the title."""
    page = (ROOT / name).read_text("utf-8")
    page = re.sub(r"\n?%s.*?%s" % (re.escape(START), re.escape(END)), "", page, flags=re.S)
    home = (ROOT / "index.html").read_text("utf-8")
    e = lambda s: html.escape(s, quote=True)
    image = SITE + "media/share.jpg?v=" + hashlib.sha256(PICTURE.read_bytes()).hexdigest()[:10]
    tags = [("property", "og:site_name", "Videogram"), ("property", "og:type", "website"), ("property", "og:url", SITE + PAGES[name]),
            ("property", "og:title", find(r"<title>(.*?)</title>", page, name)),
            ("property", "og:description", find(r'<meta name="description" content="(.*?)">', home, "index.html")),
            ("property", "og:image", image), ("property", "og:image:width", "1200"), ("property", "og:image:height", "630"),
            ("property", "og:image:alt", ALT), ("name", "twitter:card", "summary_large_image")]
    block = "\n".join([START] + ['<meta %s="%s" content="%s">' % (a, k, e(v)) for a, k, v in tags] + [END])
    return page.replace("</title>", "</title>\n" + block, 1)


def main():
    d = words()
    fresh = PICTURE.exists() and MADE.exists() and json.loads(MADE.read_text()) == stamp(d)
    if "--check" in sys.argv:
        old = [] if fresh else ["media/share.jpg"]
        if PICTURE.exists():
            old += [n for n in PAGES if tagged(n) != (ROOT / n).read_text("utf-8")]
        if old:
            sys.exit("Out of date, run tools/share-image/make.py: " + ", ".join(old))
        print("The link preview matches the pages.")
        return
    if not fresh:
        draw(d)
        MADE.write_text(json.dumps(stamp(d)) + "\n")
        print("Drew media/share.jpg: look at it before publishing.")
    for n in PAGES:
        (ROOT / n).write_text(tagged(n), "utf-8")


if __name__ == "__main__":
    main()
