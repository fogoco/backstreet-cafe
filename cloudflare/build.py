#!/usr/bin/env python3
"""Build backstreetcafe.com.au for Cloudflare Pages.

Cloudflare runs:   python3 cloudflare/build.py     (output directory: dist)

The repo root is the site, as it was on Netlify, plus source files that must
not be published. This script copies the public files into dist/, publishes
the home page as dist/index.html, adds Cloudflare's _redirects and _headers,
and builds a 404 page from the About page so it always carries the current
nav and footer. If a check fails the build stops, and Cloudflare keeps the
last good deployment live.

Standard library only: no npm, no pip.
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "cloudflare"
DIST = ROOT / "dist"

# Never published. Everything else at the repo root is, so a new page or
# image added at the root goes live without touching this script.
SKIP_DIRS = {"src", "supabase", "node_modules", "dist", "cloudflare"}
SKIP_FILES = {
    "index.html",            # Netlify-era meta-refresh stub; replaced below
    "backstreet-cafe.html",  # published as dist/index.html
    "netlify.toml",
    "package.json",
    "package-lock.json",
    "vite.config.js",
}
SKIP_SUFFIXES = {".py", ".jsx", ".ts", ".tsx", ".md"}

MAX_FILE_BYTES = 25 * 1024 * 1024  # Cloudflare Pages limit per file
MAX_FILES = 20000                   # Cloudflare Pages limit per deployment

NOT_FOUND_SECTION = """
<!-- NOT FOUND: built by cloudflare/build.py -->
<section style="min-height:70vh;display:flex;align-items:center;justify-content:center;padding:160px 24px 96px;">
  <div style="max-width:560px;">
    <div class="section-label"><span>Error 404</span></div>
    <h1 class="section-title">This page isn't on the menu.</h1>
    <p class="section-body">The link may be old, or the page may have moved. Everything else is right where it was.</p>
    <p style="display:flex;flex-wrap:wrap;gap:16px;align-items:center;">
      <a class="btn-primary" href="/menu">See the menu</a>
      <a class="btn-primary" href="/find-us">Find us</a>
      <a class="btn-ghost" href="/">Home &rarr;</a>
    </p>
  </div>
</section>
"""


def fail(message):
    print("BUILD STOPPED: " + message, file=sys.stderr)
    sys.exit(1)


def copy_public_files():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    for path in sorted(ROOT.iterdir()):
        name = path.name
        if name.startswith("."):
            continue
        if path.is_dir():
            if name not in SKIP_DIRS:
                shutil.copytree(path, DIST / name, ignore=shutil.ignore_patterns(".*"))
        elif name not in SKIP_FILES and path.suffix.lower() not in SKIP_SUFFIXES:
            shutil.copy2(path, DIST / name)
    shutil.copy2(ROOT / "backstreet-cafe.html", DIST / "index.html")
    for name in ("_redirects", "_headers"):
        shutil.copy2(HERE / name, DIST / name)


def make_404():
    about = (ROOT / "about.html").read_text(encoding="utf-8")
    head_end = about.find("</head>")
    nav_end = about.find("</nav>")
    footer = about.find("<footer")
    if not (0 < head_end < nav_end < footer):
        fail("about.html no longer has </head>, </nav> and <footer> in that order; "
             "the 404 page is built from them")
    # Keep the head's icons, fonts and stylesheet; drop the canonical link,
    # the social tags and the structured data, which describe the About page.
    links = [tag for tag in re.findall(r"<link\b[^>]*>", about[:head_end])
             if 'rel="canonical"' not in tag]
    head = "\n".join([
        "<!doctype html>",
        '<html lang="en-AU">',
        "<head>",
        '<meta charset="UTF-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">',
        "<title>Page not found | Backstreet Cafe, Mooloolaba</title>",
        '<meta name="robots" content="noindex">',
        *links,
        "</head>",
    ])
    body_and_nav = about[head_end + len("</head>"):nav_end + len("</nav>")]
    body_and_nav = body_and_nav.replace('class="nav-logo" href="#"', 'class="nav-logo" href="/"', 1)
    page = head + body_and_nav + "\n" + NOT_FOUND_SECTION + about[footer:]
    (DIST / "404.html").write_text(page, encoding="utf-8")


def check():
    must_exist = [
        "index.html", "404.html", "about.html", "menu.html", "find-us.html",
        "robots.txt", "sitemap.xml", "admin/index.html",
        "assets/site.css", "assets/site.js", "assets/menu-data.json",
        "google03c7638893abac07.html",  # Search Console verification: never lose it
        "_redirects", "_headers",
    ]
    missing = [name for name in must_exist if not (DIST / name).is_file()]
    if missing:
        fail("missing from dist/: " + ", ".join(missing))

    must_not_exist = ["netlify.toml", "package.json", "src", "supabase",
                      "build-menu.py", "build-pages.py", "cloudflare"]
    leaked = [name for name in must_not_exist if (DIST / name).exists()]
    if leaked:
        fail("source files would be published: " + ", ".join(leaked))

    home = (DIST / "index.html").read_text(encoding="utf-8")
    if '<link rel="canonical" href="https://backstreetcafe.com.au/">' not in home:
        fail("the home page has lost its canonical link to https://backstreetcafe.com.au/")

    not_found = (DIST / "404.html").read_text(encoding="utf-8")
    for marker in ("/assets/site.css", "</nav>", "</footer>", 'name="robots" content="noindex"'):
        if marker not in not_found:
            fail("404.html is missing " + marker)

    files = [p for p in DIST.rglob("*") if p.is_file()]
    too_big = [str(p.relative_to(DIST)) for p in files if p.stat().st_size > MAX_FILE_BYTES]
    if too_big:
        fail("over Cloudflare's 25 MiB per-file limit: " + ", ".join(too_big))
    if len(files) > MAX_FILES:
        fail("%d files is over Cloudflare's %d-file limit" % (len(files), MAX_FILES))

    total_mb = sum(p.stat().st_size for p in files) / 1024 / 1024
    print("dist/ ready: %d files, %.1f MB" % (len(files), total_mb))


if __name__ == "__main__":
    copy_public_files()
    make_404()
    check()
