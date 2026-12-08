#!/usr/bin/env python3
"""Build the Beyond Prices site into ./docs/.

Reads   content/     everything an editor can change (see .pages.yml for the editing forms):
                       settings.yml, home.yml, contact.yml, performance.yml
                       pages/*.md      About, Philosophy
                       memos/*.md      one file per Monthly Memo
                       insights/*.md   one file per research PDF
                       research/, images/, data/performance.json
        src/assets/  the design: style.css, site.js, charts.js
Writes  docs/        plain HTML, CSS and JS.

    pip install -r requirements.txt     (Markdown and PyYAML; once)
    python3 build.py                    build
    python3 build.py --serve            build, then preview at http://localhost:8000

On GitHub this runs automatically after every change (.github/workflows/deploy.yml).
All links are written relative to each page, so the site works at any address.
"""
import datetime
import functools
import html
import http.server
import json
import os
import re
import shutil
import sys

try:
    import markdown
    import yaml
except ImportError:
    sys.exit("Missing libraries. Run:  pip install -r requirements.txt")

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
ASSETS = os.path.join(ROOT, "src", "assets")
OUT = os.path.join(ROOT, "docs")

SITE = "Beyond Prices"
NAV = [("About", "/about/"), ("Philosophy", "/philosophy/"), ("Performance", "/performance/"),
       ("Insights", "/insights/"), ("Memos", "/monthly-memos/"), ("Contact", "/contact/")]
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
FONTS = ("https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;"
         "0,6..72,600;1,6..72,400&family=Inter:wght@400;500;600&display=swap")
SUBSCRIBE_EMBED_FILE = os.path.join(CONTENT, "subscribe-embed.html")
esc = html.escape


# ---------- reading content ----------

def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as f:
        return f.read()


def load_yaml(name):
    return yaml.safe_load(read(CONTENT, name)) or {}


def load_markdown(path):
    """A Markdown file with YAML front matter -> (fields, body)."""
    text = read(path)
    found = re.match(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", text, flags=re.S)
    if not found:
        return {}, text
    return yaml.safe_load(found.group(1)) or {}, found.group(2)


def load_folder(name):
    folder = os.path.join(CONTENT, name)
    entries = []
    for filename in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if filename.endswith(".md"):
            fields, body = load_markdown(os.path.join(folder, filename))
            entries.append({"file": filename, "stem": filename[:-3], "fields": fields, "body": body})
    return entries


def as_date(value):
    """Dates arrive as 'YYYY-MM-DD' text or as a date, depending on how the file was saved."""
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    found = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", str(value or ""))
    return datetime.date(int(found.group(1)), int(found.group(2)), int(found.group(3))) if found else None


def long_date(d):
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"


def text(value):
    return esc(str(value if value is not None else "").strip(), quote=False)


def render_markdown(body):
    """Markdown -> HTML. Inside a quote block, any paragraph after the first is its source line."""
    out = markdown.markdown(body or "", extensions=["tables", "sane_lists"], output_format="html")

    def quote(match):
        paragraphs = re.findall(r"<p>(.*?)</p>", match.group(1), flags=re.S)
        if len(paragraphs) < 2:
            return match.group(0)
        refs = "".join(f'<p class="ref">{p}</p>' for p in paragraphs[1:])
        return f"<blockquote><p>{paragraphs[0]}</p></blockquote>{refs}"
    return re.sub(r"<blockquote>\s*(.*?)\s*</blockquote>", quote, out, flags=re.S)


# ---------- shared page pieces ----------

def prefix_for(path):
    """'/monthly-memos/october-2026/' -> '../../'   and   '/' -> ''"""
    return "../" * len([p for p in path.strip("/").split("/") if p])


def relink(markup, prefix):
    """Point site-absolute links (/about/, /research/x.pdf) at relative ones."""
    def fix(match):
        attr, target = match.group(1), match.group(2)
        return f'{attr}="{prefix}{target}"' if (prefix or target) else f'{attr}="./"'
    return re.sub(r'\b(href|src)="/(?!/)([^"]*)"', fix, markup)


def split_title(markup):
    """Wrap each word of the page's first <h1> so the title can rise into place word by word
    (style.css, "entrances"). Screen readers still get the plain title through aria-label."""
    found = re.search(r"<h1([^>]*)>(.*?)</h1>", markup, flags=re.S)
    if not found or re.search(r"<(?!br\s*/?>)", found.group(2)):
        return markup
    words, pieces = 0, []
    for line in re.split(r"<br\s*/?>", found.group(2)):
        spans = []
        for word in line.split():
            spans.append(f'<span class="w"><span style="--i:{words}">{word}</span></span>')
            words += 1
        pieces.append(" ".join(spans))
    label = esc(html.unescape(re.sub(r"\s+", " ", re.sub(r"<br\s*/?>", " ", found.group(2))).strip()), quote=True)
    title = f'<h1{found.group(1)} aria-label="{label}"><span aria-hidden="true">{"<br>".join(pieces)}</span></h1>'
    return markup[:found.start()] + title + markup[found.end():]


def layout(settings, path, tab_title, main, scripts=()):
    prefix = prefix_for(path)

    def link(label, target, ink=""):
        is_current = path.startswith(target) and target != "/"
        current = ' aria-current="page"' if is_current else ""
        return f'<a href="{prefix}{target.lstrip("/") or "./"}"{current}>{label}{ink if is_current else ""}</a>'
    # The header's current link carries a small bar that slides to the next page's link during
    # the page transition. Only one element per page may have that role, so the footer has none.
    nav = "\n".join(link(label, target, '<span class="nav-ink"></span>') for label, target in NAV)
    footer_nav = "\n".join(link(label, target) for label, target in NAV)
    home = prefix or "./"
    title = esc(f"{tab_title} · {SITE}")
    description = esc(str(settings.get("description") or ""), quote=True)
    script_tags = "\n".join(f'<script src="{prefix}assets/{name}" defer></script>' for name in ("site.js",) + tuple(scripts))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<meta property="og:title" content="{esc(f"{tab_title} · {SITE}", quote=True)}">
<meta property="og:description" content="{description}">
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
<div class="byline">A perspective by <strong>{text(settings.get("author"))}</strong></div>
</div>
<nav class="nav" aria-label="Main">
{nav}
</nav>
</header>
<main>
{relink(split_title(main), prefix)}
</main>
<footer class="footer wrap">
<div class="footer-top">
<a class="brand" href="{home}">BEYOND PRICES</a>
<nav class="footer-nav" aria-label="Footer">
{footer_nav}
</nav>
</div>
<p class="fineprint">{text(settings.get("disclaimer"))}</p>
<div class="fineprint">{text(settings.get("footer_note"))}</div>
</footer>
{script_tags}
</body>
</html>
"""


# ---------- performance data ----------

def merged_performance(perf):
    """The history in data/performance.json plus the rows added in the Performance form.
    A row is a date and each line's cumulative return in percent (826.24 means +826.24%).
    A row whose date already exists replaces that day's figures."""
    data = json.loads(read(CONTENT, "data", "performance.json"))
    plans = [("fx", "fx_updates", ["portfolio", "net"]), ("equity", "equity_updates", ["value"])]
    for key, field, columns in plans:
        chart = data.get(key)
        if not chart:
            continue
        rows = {date: [s["values"][i] for s in chart["series"]] for i, date in enumerate(chart["dates"])}
        for row in perf.get(field) or []:
            when = as_date((row or {}).get("date"))
            try:
                values = [100 + float(row[c]) for c in columns[:len(chart["series"])]]
            except (KeyError, TypeError, ValueError):
                print(f"  skipped an incomplete {key} row: {row}")
                continue
            if when:
                rows[when.isoformat()] = values
        chart["dates"] = sorted(rows)
        years = (as_date(chart["dates"][-1]) - as_date(chart["dates"][0])).days / 365.25
        for i, series in enumerate(chart["series"]):
            series["values"] = [rows[d][i] for d in chart["dates"]]
            series["cumulative"] = series["values"][-1] / 100 - 1
            series["annualized"] = (series["values"][-1] / 100) ** (1 / years) - 1 if years > 0 else 0
    return data


def performance_main(perf, data):
    sections = []
    for key, heading in (("fx", perf.get("fx_heading")), ("equity", perf.get("equity_heading"))):
        chart = data.get(key)
        if not chart:
            continue
        first, last = chart["dates"][0], chart["dates"][-1]
        metrics = "".join(
            f'<div><span class="metric-label">{text(s["name"])}</span><strong>{s["annualized"] * 100:.2f}%</strong>'
            f'<span class="metric-label">Annualized return</span><p>Cumulative return {s["cumulative"] * 100:.2f}%</p></div>'
            for s in chart["series"])
        sections.append(
            f'<section class="perf-section"><h2>{text(heading)}</h2>'
            f'<p class="period">{first} to {last} · As of {long_date(as_date(last))}</p>'
            f'<div class="metrics">{metrics}</div>'
            f'<div class="legend" id="legend-{key}"></div>'
            f'<div class="chart" id="{key}" tabindex="0" role="group" aria-label="{text(heading)} indexed return chart. '
            f'Use left and right arrow keys to inspect observations."></div>'
            f'<p class="readout" id="readout-{key}" aria-live="polite"></p></section>')
    return f'<div class="performance"><div class="page-title"><h1>{text(perf.get("title"))}</h1></div>{"".join(sections)}</div>'


# ---------- pages ----------

def memo_records(entries):
    """Sort memos newest first and give each its web address: /monthly-memos/<month>-<year>/."""
    memos, used = [], set()
    for entry in entries:
        when = as_date(entry["fields"].get("date"))
        if not when:
            print(f"  skipped memo {entry['file']}: it has no date")
            continue
        memos.append({**entry, "date": when})
    memos.sort(key=lambda m: (m["date"], m["file"]))
    for memo in memos:  # oldest first, so an existing memo's address never changes when one is added
        slug = base = f"{MONTHS[memo['date'].month - 1].lower()}-{memo['date'].year}"
        n = 2
        while slug in used:
            slug, n = f"{base}-{n}", n + 1
        used.add(slug)
        memo["path"] = f"/monthly-memos/{slug}/"
        memo["label"] = str(memo["fields"].get("date_label") or "").strip() or long_date(memo["date"])
    return memos[::-1]


def memo_entry(memo):
    f = memo["fields"]
    return (f'<article class="research-entry"><p class="research-date">{text(memo["label"])}</p>'
            f'<h2><a href="{memo["path"]}">{text(f.get("headline") or f.get("title"))}</a></h2>'
            f'<p class="research-subtitle">{text(f.get("title"))}</p>'
            f'<p class="research-credit">{text(f.get("author"))}</p>'
            f'<div class="research-links"><a href="{memo["path"]}">Read memo →</a></div></article>')


def memo_main(memo):
    f = memo["fields"]
    body = render_markdown(memo["body"])
    # A drop cap on the first paragraph that starts with a letter.
    body = re.sub(r"<p>(\s*[A-Za-z])", r'<p class="dropcap">\1', body, count=1)
    subtitle = f'<p class="subtitle">{text(f.get("headline"))}</p>' if f.get("headline") else ""
    return (f'<article class="article memo"><a class="memo-back" href="/monthly-memos/">← Monthly Memos</a>'
            f'<h1>{text(f.get("title"))}</h1>{subtitle}'
            f'<p class="credit"><em>By {text(f.get("author"))} | {text(memo["label"])}</em></p>{body}</article>')


def insight_entry(entry):
    f = entry["fields"]
    when = as_date(f.get("date"))
    label = str(f.get("date_label") or "").strip() or (long_date(when) if when else "")
    if f.get("pages"):
        label += f" · {int(f['pages'])} pages"
    pdf = str(f.get("pdf") or "").strip()
    title = text(f.get("title"))
    if pdf:
        title = f'<a href="{esc(pdf)}" target="_blank" rel="noopener">{title}</a>'
        links = (f'<div class="research-links"><a href="{esc(pdf)}" target="_blank" rel="noopener">Read research ↗</a>'
                 f'<a href="{esc(pdf)}" download>Download PDF ↓</a></div>')
    else:
        links = ""
    subtitle = f'<p class="research-subtitle">{text(f.get("subtitle"))}</p>' if f.get("subtitle") else ""
    return (f'<article class="research-entry"><p class="research-date">{text(label)}</p><h2>{title}</h2>{subtitle}'
            f'<p class="research-credit">{text(f.get("author"))}</p>{links}</article>')


def contact_main(contact):
    rows = ""
    if contact.get("email"):
        email = text(contact["email"])
        rows += f'<div class="contact-row"><h2>{text(contact.get("email_label") or "Email")}</h2><a href="mailto:{email}">{email}</a></div>'
    for item in contact.get("links") or []:
        if item and item.get("url"):
            rows += (f'<div class="contact-row"><h2>{text(item.get("label"))}</h2>'
                     f'<a href="{esc(str(item["url"]))}" target="_blank" rel="noopener noreferrer">{text(item.get("text") or item["url"])}</a></div>')
    return f'<article class="article contact"><h1>{text(contact.get("title"))}</h1>{rows}</article>'


def closing_band(settings, latest):
    """The green band at the foot of the home page: a subscribe form if one is configured, else two buttons."""
    embed = read(SUBSCRIBE_EMBED_FILE).strip() if os.path.exists(SUBSCRIBE_EMBED_FILE) else ""
    username = str(settings.get("buttondown_username") or "").strip()
    headline = text(settings.get("subscribe_headline"))
    if embed:
        body = f'<h2 class="reveal">{headline}</h2>\n<div class="subscribe-embed">{embed}</div>'
    elif username:
        action = "https://buttondown.com/api/emails/embed-subscribe/" + esc(username, quote=True)
        body = f"""<h2 class="reveal">{headline}</h2>
<form class="subscribe" action="{action}" method="post" target="_blank">
<label class="visually-hidden" for="subscribe-email">Email address</label>
<input id="subscribe-email" type="email" name="email" placeholder="you@example.com" autocomplete="email" required>
<input type="hidden" name="embed" value="1">
<button class="btn" type="submit">Subscribe</button>
</form>"""
    else:
        return f"""<section class="closing">
<div class="wrap">
<h2 class="reveal">{text(settings.get("closing_headline"))}</h2>
<div class="actions"><a class="btn" href="{latest}">Read the latest memo</a><a class="btn" href="/contact/">Get in touch</a></div>
</div>
</section>"""
    return f"""<section class="closing" id="subscribe">
<div class="wrap">
{body}
<a class="closing-link" href="{latest}">Or read the latest memo →</a>
</div>
</section>"""


def home_main(settings, home, memos, data):
    author = text(settings.get("author"))
    since = data["fx"]["dates"][0][:4] if data.get("fx") else ""
    kicker = f'<div class="label hero-kicker rise">Track record since {since}</div>' if since else ""
    lede = f'<p class="lede">{text(home.get("lede"))}</p>' if home.get("lede") else ""
    portrait = esc(str(home.get("portrait") or "/images/portrait.jpg"))
    intro = "".join(
        f'<div class="reveal"><span class="number">{text(b.get("label"))}</span><h2>{text(b.get("heading"))}</h2>'
        f'<p>{text(b.get("text"))}</p><a href="{esc(str(b.get("link_to") or "/"))}">{text(b.get("link_text"))}</a></div>'
        for b in home.get("intro") or [] if b)
    latest = memos[0]["path"] if memos else "/monthly-memos/"
    return f"""<section class="hero wrap">
<div class="hero-text">
{kicker}
<h1>{text(home.get("headline"))}</h1>
{lede}
<div class="signature rise d3"><i></i><span>{author}</span></div>
</div>
<figure class="portrait">
<div class="portrait-frame"><div class="portrait-shot"><img src="{portrait}" alt="Portrait of {author}" width="1000" height="1250"></div></div>
<figcaption class="rise d3"><span>{author}</span><a class="more" href="/about/">About me →</a></figcaption>
</figure>
</section>

<section class="band" id="record">
<div class="record wrap">
<div class="record-head">
<div class="record-figure reveal"><span class="big" data-multiple-for="home-fx" aria-hidden="true"></span><h2>{text(home.get("chart_label"))}</h2></div>
<div class="legend" id="legend-home-fx"></div>
</div>
<div class="chart" id="home-fx" data-key="fx" data-compact tabindex="0" role="group" aria-label="FX cumulative return chart. Use left and right arrow keys to inspect observations."></div>
<p class="readout" id="readout-home-fx"></p>
<div class="record-foot">
<p class="fineprint">{text(settings.get("chart_note"))}</p>
<a class="more" href="/performance/">{text(home.get("chart_link_text"))}</a>
</div>
</div>
</section>

<section class="intro wrap">
{intro}
</section>

<section class="home-memos wrap">
<div class="section-head reveal"><h2>Monthly Memos</h2><a class="more" href="/monthly-memos/">All memos →</a></div>
{chr(10).join(memo_entry(m) for m in memos[:3])}
</section>

{closing_band(settings, latest)}"""


# ---------- build ----------

def build():
    settings = load_yaml("settings.yml")
    home = load_yaml("home.yml")
    contact = load_yaml("contact.yml")
    perf = load_yaml("performance.yml")
    data = merged_performance(perf)
    memos = memo_records(load_folder("memos"))
    insights = sorted(load_folder("insights"),
                      key=lambda e: as_date(e["fields"].get("date")) or datetime.date.min, reverse=True)

    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(ASSETS, os.path.join(OUT, "assets"))
    for folder in ("research", "images"):
        if os.path.isdir(os.path.join(CONTENT, folder)):
            shutil.copytree(os.path.join(CONTENT, folder), os.path.join(OUT, folder))
    os.makedirs(os.path.join(OUT, "data"))
    with open(os.path.join(OUT, "data", "performance.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))
    open(os.path.join(OUT, ".nojekyll"), "w").close()
    if os.path.exists(os.path.join(ROOT, "CNAME")):
        shutil.copy(os.path.join(ROOT, "CNAME"), OUT)

    pages = [("/", "Home", home_main(settings, home, memos, data), ("charts.js",)),
             ("/performance/", perf.get("title") or "Performance", performance_main(perf, data), ("charts.js",)),
             ("/insights/", "Insights",
              f'<div class="research-list"><h1>Insights</h1>{"".join(insight_entry(e) for e in insights)}</div>', ()),
             ("/monthly-memos/", "Monthly Memos",
              f'<div class="research-list"><h1>Monthly Memos</h1>{"".join(memo_entry(m) for m in memos)}</div>', ()),
             ("/contact/", contact.get("title") or "Contact", contact_main(contact), ())]
    for entry in load_folder("pages"):
        f = entry["fields"]
        subtitle = f'<p class="subtitle">{text(f.get("subtitle"))}</p>' if f.get("subtitle") else ""
        main = f'<article class="article"><h1>{text(f.get("title"))}</h1>{subtitle}{render_markdown(entry["body"])}</article>'
        pages.append((f"/{entry['stem']}/", f.get("tab_title") or f.get("title") or entry["stem"], main, ()))
    for memo in memos:
        pages.append((memo["path"], memo["fields"].get("title") or "Memo", memo_main(memo), ()))

    for path, tab_title, main, scripts in pages:
        target = os.path.join(OUT, path.strip("/"), "index.html")
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "w", encoding="utf-8") as f:
            f.write(layout(settings, path, str(tab_title), main, scripts))

    missing = ('<article class="article"><h1>Page not found</h1><p class="subtitle">That page has moved or never existed.</p>'
               '<p><a href="./">Back to the home page</a></p></article>')
    with open(os.path.join(OUT, "404.html"), "w", encoding="utf-8") as f:
        # GitHub serves this file at any missing address, so its links must not be relative.
        base = "/" + (os.environ.get("SITE_BASE", "").strip("/") + "/").lstrip("/")
        page = layout(settings, "/", "Page not found", missing)
        f.write(page.replace("<head>", f'<head>\n<base href="{base}">', 1))
    print(f"Built {len(pages)} pages into docs/  (latest data: {data['fx']['dates'][-1] if data.get('fx') else 'none'})")


if __name__ == "__main__":
    build()
    if "--serve" in sys.argv:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=OUT)
        print("Preview at http://localhost:8000  (Ctrl+C to stop)")
        http.server.ThreadingHTTPServer(("127.0.0.1", 8000), handler).serve_forever()
