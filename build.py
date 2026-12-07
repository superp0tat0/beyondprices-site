#!/usr/bin/env python3
"""Build the Beyond Prices site into ./docs/ (the folder GitHub Pages serves).

Reads   content/   the words, PDFs and chart data (imported once by import_content.py, edited by hand afterwards)
        src/assets the design: style.css, site.js, charts.js, portrait.jpg
Writes  docs/      plain HTML, CSS and JS. No frameworks, nothing to install.

    python3 build.py            build
    python3 build.py --serve    build, then preview at http://localhost:8000

All links are written relative to each page, so the site works the same at
beyondprices.ca, at <user>.github.io/<repo>/ and from the local preview.
"""
import functools
import html
import http.server
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
ASSETS = os.path.join(ROOT, "src", "assets")
OUT = os.path.join(ROOT, "docs")

NAV = [("About", "/about/"), ("Philosophy", "/philosophy/"), ("Performance", "/performance/"),
       ("Insights", "/insights/"), ("Memos", "/monthly-memos/"), ("Contact", "/contact/")]
AUTHOR = "Francie Chen"
# Added in the redesign (not part of the original site's text). Edit or empty these freely.
DISCLAIMER = ("Beyond Prices shares personal views for general information only. It is not investment advice "
              "or an offer of any service. Past performance does not guarantee future results.")
CHART_NOTE = "Past performance does not guarantee future results."
CLOSING_HEADLINE = "A new memo every month."

# E-mail subscription (GitHub Pages cannot receive forms itself, so a newsletter service does it).
# Pick ONE of the two; leave both empty and the home page shows two plain buttons instead of a form.
#   Buttondown: put the account's username here. The form below posts straight to Buttondown,
#               styled like the rest of the site.
#   beehiiv:    in beehiiv, build a subscribe form, click "Get embed code", and paste the whole
#               snippet into a new file  content/subscribe-embed.html  (leave the username empty).
BUTTONDOWN_USERNAME = ""
SUBSCRIBE_HEADLINE = "One memo a month, by email."
SUBSCRIBE_EMBED_FILE = os.path.join(CONTENT, "subscribe-embed.html")
FONTS = ("https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;"
         "0,6..72,600;1,6..72,400&family=Inter:wght@400;500;600&display=swap")


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


def prefix_for(path):
    """'/monthly-memos/october-2026/' -> '../../'   and   '/' -> ''"""
    return "../" * len([p for p in path.strip("/").split("/") if p])


def relink(markup, prefix, source):
    """Point the original site's absolute links (/about/, /research/x.pdf) at relative ones."""
    markup = markup.replace('="' + source + "/", '="/')
    def fix(match):
        attr, target = match.group(1), match.group(2)
        return f'{attr}="{prefix}{target}"' if (prefix or target) else f'{attr}="./"'
    return re.sub(r'\b(href|src)="/(?!/)([^"]*)"', fix, markup)


def split_title(markup):
    """Wrap each word of the page's first <h1> so the title can rise into place word by word
    (style.css, "entrances"). Screen readers still get the plain title through aria-label."""
    found = re.search(r"<h1([^>]*)>(.*?)</h1>", markup, flags=re.S)
    if not found or re.search(r"<(?!br\s*/?>)", found.group(2)):
        return markup  # no title, or a title with its own inline markup: leave it alone
    words, pieces = 0, []
    for line in re.split(r"<br\s*/?>", found.group(2)):
        spans = []
        for word in line.split():
            spans.append(f'<span class="w"><span style="--i:{words}">{word}</span></span>')
            words += 1
        pieces.append(" ".join(spans))
    label = html.escape(html.unescape(re.sub(r"\s+", " ", re.sub(r"<br\s*/?>", " ", found.group(2))).strip()), quote=True)
    title = f'<h1{found.group(1)} aria-label="{label}"><span aria-hidden="true">{"<br>".join(pieces)}</span></h1>'
    return markup[:found.start()] + title + markup[found.end():]


def memo_details(markup):
    """On a memo page, mark the byline paragraph (one that is only italic text) and give the first
    real paragraph a drop cap. Purely presentational: no words change."""
    markup = re.sub(r"<p>(\s*<em>[^<]*</em>\s*)</p>", r'<p class="credit">\1</p>', markup, count=1)
    return re.sub(r"<p>(\s*[A-Za-z])", r'<p class="dropcap">\1', markup, count=1)


def first(pattern, text, what):
    found = re.search(pattern, text, flags=re.S)
    if not found:
        sys.exit(f"build.py could not find {what} in the imported content. Has content/ been edited?")
    return found


def layout(page, main, prefix, scripts=()):
    here = page["path"]
    def link(label, target, ink=""):
        is_current = here.startswith(target) and target != "/"
        current = ' aria-current="page"' if is_current else ""
        return f'<a href="{prefix}{target.lstrip("/") or "./"}"{current}>{label}{ink if is_current else ""}</a>'
    # The header's current link carries a small bar that slides to the next page's link during
    # the page transition. Only one element per page may have that role, so the footer has none.
    nav = "\n".join(link(label, target, '<span class="nav-ink"></span>') for label, target in NAV)
    footer_nav = "\n".join(link(label, target) for label, target in NAV)
    home = prefix or "./"
    script_tags = "\n".join(f'<script src="{prefix}assets/{name}" defer></script>' for name in ("site.js",) + tuple(scripts))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(page["title"])}</title>
<meta name="description" content="{html.escape(page["description"], quote=True)}">
<meta property="og:title" content="{html.escape(page["title"], quote=True)}">
<meta property="og:description" content="{html.escape(page["description"], quote=True)}">
<meta property="og:type" content="website">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="{prefix}assets/style.css">
<script>
(function () {{
  // 'first' marks the first page of a visit, so the full entrance plays once per session.
  var first = true;
  try {{ first = !sessionStorage.getItem('bp-seen'); sessionStorage.setItem('bp-seen', '1'); }} catch (e) {{}}
  document.documentElement.className = 'js' + (first ? ' first' : '') + (window.CSSViewTransitionRule ? '' : ' no-vt');
}})();
</script>
</head>
<body data-base="{prefix}">
<header class="masthead wrap">
<div class="brandrow">
<a class="brand" href="{home}">BEYOND PRICES</a>
<div class="byline">A perspective by <strong>{AUTHOR}</strong></div>
</div>
<nav class="nav" aria-label="Main">
{nav}
</nav>
</header>
<main>
{main}
</main>
<footer class="footer wrap">
<div class="footer-top">
<a class="brand" href="{home}">BEYOND PRICES</a>
<nav class="footer-nav" aria-label="Footer">
{footer_nav}
</nav>
</div>
<p class="fineprint">{DISCLAIMER}</p>
<div class="fineprint">© 2026 Beyond Prices</div>
</footer>
{script_tags}
</body>
</html>
"""


def closing_band(latest):
    """The green band at the foot of the home page: a subscribe form if one is configured, else two buttons."""
    embed = read(SUBSCRIBE_EMBED_FILE).strip() if os.path.exists(SUBSCRIBE_EMBED_FILE) else ""
    if embed:
        body = f'<h2 class="reveal">{SUBSCRIBE_HEADLINE}</h2>\n<div class="subscribe-embed">{embed}</div>'
    elif BUTTONDOWN_USERNAME:
        action = "https://buttondown.com/api/emails/embed-subscribe/" + html.escape(BUTTONDOWN_USERNAME, quote=True)
        body = f"""<h2 class="reveal">{SUBSCRIBE_HEADLINE}</h2>
<form class="subscribe" action="{action}" method="post" target="_blank">
<label class="visually-hidden" for="subscribe-email">Email address</label>
<input id="subscribe-email" type="email" name="email" placeholder="you@example.com" autocomplete="email" required>
<input type="hidden" name="embed" value="1">
<button class="btn" type="submit">Subscribe</button>
</form>"""
    else:
        return f"""<section class="closing">
<div class="wrap">
<h2 class="reveal">{CLOSING_HEADLINE}</h2>
<div class="actions"><a class="btn" href="{latest}">Read the latest memo</a><a class="btn" href="/contact/">Get in touch</a></div>
</div>
</section>"""
    return f"""<section class="closing" id="subscribe">
<div class="wrap">
{body}
<a class="closing-link" href="{latest}">Or read the latest memo →</a>
</div>
</section>"""


def home_main(original, memos_page, data, prefix):
    """The home page is the one page whose layout changed, so its original pieces are placed one by one."""
    heading = first(r"<h1[^>]*>(.*?)</h1>", original, "the home page headline").group(1)
    lines = [part.strip() for part in re.split(r"<br\s*/?>", heading) if part.strip()]
    headline, lede = lines[0], " ".join(lines[1:])
    intro = first(r'<section class="intro">(.*?)</section>', original, "the home page intro section").group(1)
    intro = intro.replace("<div>", '<div class="reveal">')
    chart_label = first(r'class="home-fx-label"[^>]*>(.*?)</div>', original, "the home chart label").group(1).strip()
    chart_link = first(r'<a class="home-fx-link" href="([^"]*)"[^>]*>(.*?)</a>', original, "the home chart link")
    memos = re.findall(r'<article class="research-entry">.*?</article>', memos_page, flags=re.S)[:3]
    latest = re.search(r'href="([^"]+)"', memos[0]).group(1) if memos else "/monthly-memos/"
    since = data["fx"]["dates"][0][:4] if data else ""
    kicker = f'<div class="label hero-kicker rise">Track record since {since}</div>' if since else ""
    lede_html = f'<p class="lede">{lede}</p>' if lede else ""
    return f"""<section class="hero wrap">
<div class="hero-text">
{kicker}
<h1>{headline}</h1>
{lede_html}
<div class="signature rise d3"><i></i><span>{AUTHOR}</span></div>
</div>
<figure class="portrait">
<div class="portrait-frame"><div class="portrait-shot"><img src="/assets/portrait.jpg" alt="Portrait of {AUTHOR}" width="1000" height="1250"></div></div>
<figcaption class="rise d3"><span>{AUTHOR}</span><a class="more" href="/about/">About me →</a></figcaption>
</figure>
</section>

<section class="band" id="record">
<div class="record wrap">
<div class="record-head">
<div class="record-figure reveal"><span class="big" data-multiple-for="home-fx" aria-hidden="true"></span><h2>{chart_label}</h2></div>
<div class="legend" id="legend-home-fx"></div>
</div>
<div class="chart" id="home-fx" data-key="fx" data-compact tabindex="0" role="group" aria-label="FX cumulative return chart. Use left and right arrow keys to inspect observations."></div>
<p class="readout" id="readout-home-fx"></p>
<div class="record-foot">
<p class="fineprint">{CHART_NOTE}</p>
<a class="more" href="{chart_link.group(1)}">{chart_link.group(2).strip()}</a>
</div>
</div>
</section>

<section class="intro wrap">
{intro.strip()}
</section>

<section class="home-memos wrap">
<div class="section-head reveal"><h2>Monthly Memos</h2><a class="more" href="/monthly-memos/">All memos →</a></div>
{chr(10).join(memos)}
</section>

{closing_band(latest)}"""


def build():
    site = json.loads(read(CONTENT, "site.json"))
    pages = {page["path"]: page for page in site["pages"]}
    body = {path: read(CONTENT, "pages", page["slug"] + ".html") for path, page in pages.items()}
    data_file = os.path.join(CONTENT, "data", "performance.json")
    data = json.loads(read(data_file)) if os.path.exists(data_file) else None

    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(ASSETS, os.path.join(OUT, "assets"))
    for folder in ("research", "data"):
        if os.path.isdir(os.path.join(CONTENT, folder)):
            shutil.copytree(os.path.join(CONTENT, folder), os.path.join(OUT, folder))
    open(os.path.join(OUT, ".nojekyll"), "w").close()
    if os.path.exists(os.path.join(ROOT, "CNAME")):
        shutil.copy(os.path.join(ROOT, "CNAME"), OUT)

    for path, page in pages.items():
        prefix = prefix_for(path)
        scripts = ()
        if path == "/":
            main = home_main(body[path], body.get("/monthly-memos/", ""), data, prefix)
            scripts = ("charts.js",)
        else:
            # Every other page keeps its original markup; style.css restyles the same class names.
            main = re.sub(r"<script\b[^>]*>.*?</script>", "", body[path], flags=re.S).strip()
            if 'class="chart"' in main:
                scripts = ("charts.js",)
            if 'class="article memo"' in main:
                main = memo_details(main)
        document = layout(page, relink(split_title(main), prefix, site.get("source", "")), prefix, scripts)
        target = os.path.join(OUT, path.strip("/"), "index.html")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            f.write(document)

    missing = layout({"path": "/404", "title": "Page not found · Beyond Prices", "description": ""},
                     '<article class="article"><h1>Page not found</h1><p class="subtitle">That page has moved or never existed.</p>'
                     '<p><a href="/">Back to the home page</a></p></article>', "/")
    with open(os.path.join(OUT, "404.html"), "w", encoding="utf-8") as f:
        f.write(missing)
    print(f"Built {len(pages)} pages into docs/")


if __name__ == "__main__":
    if not os.path.exists(os.path.join(CONTENT, "site.json")):
        sys.exit("No content yet. Run  python3 import_content.py  first.")
    build()
    if "--serve" in sys.argv:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=OUT)
        print("Preview at http://localhost:8000  (Ctrl+C to stop)")
        http.server.ThreadingHTTPServer(("127.0.0.1", 8000), handler).serve_forever()
