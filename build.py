#!/usr/bin/env python3
"""
Build script for sherlockproject.xyz.

Converts the markdown pages in 'src/' into HTML using the templates in
'templates/' and writes the finished static site to 'site/'.

    python3 build.py            # build the site
    python3 build.py --serve    # build, then serve it on http://localhost:8000

Environment variables:
    SITE_URL       absolute URL of the site, used in meta tags and the sitemap
    GITHUB_TOKEN   optional, used when fetching the star count (higher rate limit)
    OFFLINE=1      don't fetch the star count, show the fallback instead

Dependencies: markdown, pygments  (pip install -r requirements.txt)
"""

import argparse
import html
import http.server
import io
import json
import os
import re
import shutil
import sys
import urllib.request
from datetime import date
from pathlib import Path

try:
    import markdown
    from pygments import highlight
    from pygments.formatters import HtmlFormatter
    from pygments.lexers import BashLexer, BashSessionLexer, get_lexer_by_name
    from pygments.token import Name, Operator, Text, Whitespace
    from pygments.util import ClassNotFound
except ImportError as e:
    sys.exit(f"\033[31m✘\033[0m Missing dependency: {e.name} (pip install -r requirements.txt)")

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
SITE = ROOT / "site"
TEMPLATES = ROOT / "templates"

# Site settings
SITE_URL = os.environ.get("SITE_URL", "https://docs.sherlockproject.org").rstrip("/")
SITE_NAME = "Sherlock Project"
SITE_DESCRIPTION = "Hunt down social media accounts by username across 400+ social networks"
GITHUB_REPO = "sherlock-project/sherlock"

# Shown when the star count can't be fetched
STARS_FALLBACK = "100K+"

# Sidebar navigation: (group, [page names]). A page name is its file name in
# 'src/' without '.md'. The order here is also used for the previous/next links.
NAV = [
    ("Get started", ["index", "installation", "usage", "sites"]),
    ("Contributing", ["contribute", "adding-sites"]),
]

# Pages that are built but are not expected to be in NAV
UNLISTED = {"404"}

# Icons for the 'icon' front matter key and for <i data-icon="..."></i> in
# pages. Paths are from Lucide (https://lucide.dev, ISC license), 24x24 grid.
ICONS = {
    "home": '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><path d="M9 22V12h6v10"/>',
    "download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>',
    "terminal": '<path d="m4 17 6-6-6-6"/><path d="M12 19h8"/>',
    "globe": '<circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "square-plus": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M8 12h8"/><path d="M12 8v8"/>',
    "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
}

GITHUB_SVG = ('<svg class="icon" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>')

MARKDOWN_EXTENSIONS = ["fenced_code", "tables", "md_in_html", "attr_list", "sane_lists", "toc"]
MARKDOWN_CONFIG = {
    "toc": {"permalink": "#", "permalink_class": "anchor", "permalink_title": "Link to this section", "toc_depth": "2-3"},
}


def ok(msg):
    print(f"\033[32m✔\033[0m {msg}")


def warn(msg):
    print(f"\033[33m!\033[0m {msg}")


def fail(msg):
    sys.exit(f"\033[31m✘\033[0m {msg}")


def icon(name):
    if name == "github":
        return GITHUB_SVG
    if name not in ICONS:
        fail(f"Unknown icon '{name}' (add it to ICONS in build.py)")
    return ('<svg class="icon" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')


# --- Syntax highlighting ------------------------------------------------------

class ShellLexer(BashLexer):
    """Bash, but the command at the start of each command line and its
    -flags are highlighted too, which the stock lexer leaves as plain text."""

    def get_tokens_unprocessed(self, text):
        expect_command = True
        for index, token, value in super().get_tokens_unprocessed(text):
            if token in Whitespace or (token in Text and not value.strip()):
                if "\n" in value:
                    expect_command = True
            elif token in Operator or (token in Text and value in ("|", "&&", "||", ";")):
                expect_command = value in ("|", "&&", "||", ";", "|&")
            elif token in Text and expect_command and re.fullmatch(r"[\w./][\w.+/-]*", value):
                token = Name.Function
                expect_command = value == "sudo"  # 'sudo apt': highlight both
            elif token in Name.Builtin and expect_command:
                expect_command = False
            elif token in Text and re.fullmatch(r"--?[\w-]+", value):
                token = Name.Attribute
            elif "\n" in value:  # e.g. a comment that runs to the end of the line
                expect_command = True
            else:
                expect_command = False
            yield index, token, value


class ShellSessionLexer(BashSessionLexer):
    """'$ command' lines highlighted with ShellLexer, the rest is output."""
    _innerLexerCls = ShellLexer


SHELL_ALIASES = {"bash", "sh", "shell", "zsh"}
LANGUAGE_ALIASES = {"yml": "yaml"}  # names Pygments doesn't know
SESSION_ALIASES = {"console", "shell-session", "bash-session"}
FORMATTER = HtmlFormatter(nowrap=True)


def highlight_code(code, lang):
    """Highlighted HTML for one code block. Unknown or missing languages are
    shown as plain text."""
    lexer = None
    lang = LANGUAGE_ALIASES.get(lang, lang)
    if lang in SHELL_ALIASES:
        lexer = ShellLexer()
    elif lang in SESSION_ALIASES:
        lexer = ShellSessionLexer()
    elif lang:
        try:
            lexer = get_lexer_by_name(lang)
        except ClassNotFound:
            warn(f"No syntax highlighting for language '{lang}'")
    if lexer is None:
        return html.escape(code)
    return highlight(code, lexer, FORMATTER)


def highlight_blocks(content):
    def replace(match):
        lang = (match.group(1) or "").lower()
        code = html.unescape(match.group(2)).rstrip("\n")
        label = f' data-lang="{html.escape(lang)}"' if lang else ""
        return f'<div class="code"{label}><pre><code>{highlight_code(code, lang).rstrip(chr(10))}</code></pre></div>'
    return re.sub(r'<pre><code(?: class="language-([\w+-]+)")?>(.*?)</code></pre>', replace, content, flags=re.S)


# --- Pages --------------------------------------------------------------------

def parse_page(path):
    """Split a markdown file into its front matter (a flat 'key: value' block
    between '---' lines) and its body."""
    text = path.read_text(encoding="utf-8")
    meta = {}
    match = re.match(r"\A---\s*\n(.*?)\n---\s*\n", text, re.S)
    if match:
        for line in match.group(1).splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            key, sep, value = line.partition(":")
            if not sep:
                fail(f"Invalid front matter line in {path.name}: {line!r}")
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
                value = value[1:-1]
            meta[key.strip().strip("'\"")] = value
        text = text[match.end():]
    return meta, text


def render_inline(text):
    """Render one line of markdown without the surrounding <p>."""
    out = markdown.markdown(text)
    return re.sub(r"\A<p>(.*)</p>\Z", r"\1", out, flags=re.S)


def strip_tags(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def fill(template, values):
    """Replace every {{ key }} in the template. Values are inserted in a single
    pass, so text inside a value is never treated as a placeholder."""
    def replace(match):
        key = match.group(1)
        if key not in values:
            fail(f"Unknown template placeholder: {{{{ {key} }}}}")
        return values[key]
    return re.sub(r"\{\{\s*([\w-]+)\s*\}\}", replace, template)


def page_url(name):
    return "/" if name == "index" else f"/{name}"


def nav_order():
    return [n for _, names in NAV for n in names]


def nav_group(name):
    for group, names in NAV:
        if name in names:
            return group
    return ""


def build_sidebar(pages, current):
    out = []
    for group, names in NAV:
        out.append(f'<div class="nav-group"><p class="nav-title">{html.escape(group)}</p><ul>')
        for name in names:
            page = pages[name]
            active = ' class="active" aria-current="page"' if name == current else ""
            ico = icon(page["meta"]["icon"]) if page["meta"].get("icon") else ""
            label = html.escape(page["sidebar_title"])
            out.append(f'<li><a href="{page_url(name)}"{active}>{ico}<span>{label}</span></a></li>')
        out.append("</ul></div>")
    return "\n".join(out)


def build_toc(tokens):
    """The 'On this page' list from the h2/h3 headings."""
    items = []
    for token in tokens:
        items.append(f'<li><a href="#{token["id"]}">{token["name"]}</a></li>')
        for child in token.get("children", []):
            items.append(f'<li class="sub"><a href="#{child["id"]}">{child["name"]}</a></li>')
    if len(items) < 2:
        return ""
    return '<p class="toc-title">On this page</p><ul>' + "".join(items) + "</ul>"


def build_pager(name, pages):
    order = nav_order()
    # The overview page is the landing page, it gets no previous/next links
    if name not in order or name == "index":
        return ""
    i = order.index(name)
    links = []
    if i > 0:
        prev = order[i - 1]
        links.append(f'<a class="prev" href="{page_url(prev)}" rel="prev" aria-label="Previous: {html.escape(pages[prev]["sidebar_title"])}">'
                     f'<span class="pager-title">{html.escape(pages[prev]["sidebar_title"])}</span></a>')
    if i < len(order) - 1:
        nxt = order[i + 1]
        links.append(f'<a class="next" href="{page_url(nxt)}" rel="next" aria-label="Next: {html.escape(pages[nxt]["sidebar_title"])}">'
                     f'<span class="pager-title">{html.escape(pages[nxt]["sidebar_title"])}</span></a>')
    return '<nav class="pager" aria-label="Previous and next page">' + "".join(links) + "</nav>"


def search_sections(name, page, content):
    """Split a page into one search entry per h2/h3 section."""
    content = re.sub(r'<a class="anchor"[^>]*>.*?</a>', "", content)
    parts = re.split(r'<h[23] id="([^"]+)">(.*?)</h[23]>', content, flags=re.S)
    sections = [{"id": "", "heading": "", "text": strip_tags(parts[0])}]
    for i in range(1, len(parts), 3):
        sections.append({"id": parts[i], "heading": strip_tags(parts[i + 1]), "text": strip_tags(parts[i + 2])})
    return {
        "title": page["sidebar_title"],
        "group": nav_group(name),
        "url": page_url(name),
        "sections": [s for s in sections if s["heading"] or s["text"]],
    }


def fetch_stars():
    """The repository's exact star count, or None when it can't be fetched."""
    if os.environ.get("OFFLINE"):
        return None
    request = urllib.request.Request(
        f"https://api.github.com/repos/{GITHUB_REPO}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "sherlockproject.xyz-build"},
    )
    if os.environ.get("GITHUB_TOKEN"):
        request.add_header("Authorization", f"Bearer {os.environ['GITHUB_TOKEN']}")
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            return int(json.load(response)["stargazers_count"])
    except Exception as e:  # offline, rate limited, ...
        warn(f"Could not fetch the GitHub star count ({e}), showing '{STARS_FALLBACK}'")
        return None


def compact(n):
    return f"{n / 1000:.1f}".rstrip("0").rstrip(".") + "K" if n >= 1000 else str(n)


def clean_site():
    # Empty 'site' instead of deleting it, so a server or container that has
    # the directory open keeps serving the new files.
    SITE.mkdir(exist_ok=True)
    for child in SITE.iterdir():
        shutil.rmtree(child) if child.is_dir() and not child.is_symlink() else child.unlink()


def build():
    clean_site()

    partials = {p.stem: p.read_text(encoding="utf-8") for p in TEMPLATES.glob("*.html")}
    if "page" not in partials:
        fail("templates/page.html is missing")

    # Read every page first, so the sidebar can use the titles of all pages
    pages = {}
    for path in sorted(SRC.glob("*.md")):
        meta, body = parse_page(path)
        if "title" not in meta:
            fail(f"{path.name} has no title in its front matter")
        pages[path.stem] = {
            "meta": meta,
            "body": body,
            "title": meta["title"],
            "sidebar_title": meta.get("sidebarTitle", meta["title"]),
        }

    for name in nav_order():
        if name not in pages:
            fail(f"NAV lists '{name}', but src/{name}.md does not exist")
    for name in sorted(pages.keys() - set(nav_order()) - UNLISTED):
        warn(f"src/{name}.md is not in NAV, it will only be reachable by its URL")

    stars = fetch_stars()
    if stars is not None:
        ok(f"Fetched star count: {stars:,}")

    search_index = []
    for name, page in pages.items():
        md = markdown.Markdown(extensions=MARKDOWN_EXTENSIONS, extension_configs=MARKDOWN_CONFIG)
        content = highlight_blocks(md.convert(page["body"]))
        content = re.sub(r'<i data-icon="([\w-]+)"></i>', lambda m: icon(m.group(1)), content)
        if name != "404":
            search_index.append(search_sections(name, page, content))

        description = page["meta"].get("description", "")
        description_html = render_inline(description) if description else ""
        meta_description = strip_tags(description_html) if description else SITE_DESCRIPTION
        full_title = SITE_NAME if name == "index" else f'{page["title"]} - {SITE_NAME}'
        group = nav_group(name) if name != "index" else ""

        values = {
            "name": name,
            "title": html.escape(page["title"]),
            "full_title": html.escape(full_title),
            "description": html.escape(meta_description),
            "description_html": f'<p class="description">{description_html}</p>' if description_html else "",
            "eyebrow": f'<p class="eyebrow">{html.escape(group)}</p>' if group else "",
            "url": SITE_URL + page_url(name),
            "site_url": SITE_URL,
            "site_name": html.escape(SITE_NAME),
            "github_repo": GITHUB_REPO,
            "github_url": f"https://github.com/{GITHUB_REPO}",
            "github_icon": GITHUB_SVG,
            "stars": f"{stars:,}" if stars is not None else STARS_FALLBACK,
            "stars_compact": compact(stars) if stars is not None else STARS_FALLBACK,
            "stars_count": str(stars or ""),
            "content": content,
            "sidebar": build_sidebar(pages, name),
            "toc": build_toc(md.toc_tokens),
            "pager": build_pager(name, pages),
            "year": str(date.today().year),
        }
        # Partials (e.g. head.html, header.html) can use the same placeholders
        for partial, text in partials.items():
            if partial != "page":
                values[partial] = fill(text, values)

        (SITE / f"{name}.html").write_text(fill(partials["page"], values), encoding="utf-8")
        ok(f"Built Page: {name}.html")

    (SITE / "search.json").write_text(json.dumps(search_index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    ok("Built search.json")

    urls = [page_url(n) for n in nav_order()]
    sitemap = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sitemap += [f"<url><loc>{SITE_URL}{u}</loc></url>" for u in urls]
    sitemap.append("</urlset>")
    (SITE / "sitemap.xml").write_text("\n".join(sitemap) + "\n", encoding="utf-8")
    ok("Built sitemap.xml")

    # Copy every file that is not markdown (styles, scripts, images, fonts, ...)
    for path in sorted(SRC.rglob("*")):
        if path.is_file() and path.suffix != ".md":
            dest = SITE / path.relative_to(SRC)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, dest)
            ok(f"Copied: {path.relative_to(SRC)}")

    ok("Build Complete")


class Handler(http.server.SimpleHTTPRequestHandler):
    """Serve 'site/' the way the live site does: '/usage' serves 'usage.html'
    and unknown paths get the 404 page."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SITE), **kwargs)

    def send_head(self):
        path = self.path.split("?", 1)[0].split("#", 1)[0]
        target = Path(self.translate_path(path))
        if not target.exists() and Path(str(target) + ".html").is_file():
            self.path = path + ".html"
        elif not target.exists():
            body = (SITE / "404.html").read_bytes()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return io.BytesIO(body)
        return super().send_head()


def serve(port):
    server = http.server.ThreadingHTTPServer(("0.0.0.0", port), Handler)
    ok(f"Serving site/ on http://localhost:{port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build sherlockproject.xyz into site/")
    parser.add_argument("--serve", action="store_true", help="serve the built site locally")
    parser.add_argument("--port", type=int, default=8000, help="port for --serve (default: 8000)")
    args = parser.parse_args()
    build()
    if args.serve:
        serve(args.port)
