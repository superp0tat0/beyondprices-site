#!/usr/bin/env python3
"""Copy the content of the ORIGINAL beyondprices.ca into ./content/ (run once, before the new site goes live).

What it saves, byte for byte as the live site serves it:
  content/pages/<slug>.html     the inside of each page's <main> element
  content/site.json             each page's path, <title> and meta description
  content/research/*.pdf        every PDF the pages link to
  content/data/performance.json the data file the Performance charts read

Nothing is rewritten or summarised here; build.py does the wrapping in the new design.
Only the Python standard library is used:  python3 import_content.py
"""
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://beyondprices.ca"
ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
START_PAGES = ["/", "/about/", "/philosophy/", "/performance/", "/insights/", "/monthly-memos/", "/contact/"]
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"}
NEW_SITE_MARKER = 'class="hero-text"'  # only the redesigned home page has this


def get(path):
    url = path if path.startswith("http") else BASE + path
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def slug_for(path):
    return path.strip("/").replace("/", "__") or "home"


def decode_cf_email(encoded):
    key = int(encoded[:2], 16)
    return "".join(chr(int(encoded[i:i + 2], 16) ^ key) for i in range(2, len(encoded), 2))


def undo_cloudflare_email_protection(markup):
    """Cloudflare can swap e-mail addresses for scrambled placeholders; put the real address back."""
    def link(match):
        return 'href="mailto:' + decode_cf_email(match.group(1)) + '"'
    markup = re.sub(r'href="/cdn-cgi/l/email-protection#([0-9a-f]+)"', link, markup)
    def span(match):
        return html.escape(decode_cf_email(match.group(1)))
    markup = re.sub(r'<(?:span|a)[^>]*class="__cf_email__"[^>]*data-cfemail="([0-9a-f]+)"[^>]*>.*?</(?:span|a)>', span, markup, flags=re.S)
    return re.sub(r'<script[^>]*email-decode[^>]*></script>', "", markup)


def save(relative, data):
    path = os.path.join(CONTENT, relative)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
    return path


def main():
    if os.path.exists(os.path.join(CONTENT, "site.json")) and "--force" not in sys.argv:
        sys.exit("content/ already holds an import. Run with --force to fetch it again "
                 "(only while beyondprices.ca is still the ORIGINAL site).")

    pages, queue, seen, pdfs = [], list(START_PAGES), set(), set()
    while queue:
        path = queue.pop(0)
        if path in seen:
            continue
        seen.add(path)
        try:
            raw = get(path).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            print(f"  skipped {path}: HTTP {e.code}")
            continue
        if path == "/" and NEW_SITE_MARKER in raw:
            sys.exit("beyondprices.ca is already serving the redesigned site, so there is nothing original left to import. "
                     "Edit the files in content/ directly instead.")
        found = re.search(r"<main[^>]*>(.*)</main>", raw, flags=re.S)
        if not found:
            print(f"  skipped {path}: no <main> element")
            continue
        body = undo_cloudflare_email_protection(found.group(1).strip())
        title = re.search(r"<title>(.*?)</title>", raw, flags=re.S)
        description = re.search(r'<meta\s+name="description"\s+content="(.*?)"', raw, flags=re.S)
        slug = slug_for(path)
        save(f"pages/{slug}.html", body + "\n")
        pages.append({
            "path": path,
            "slug": slug,
            "title": html.unescape(title.group(1).strip()) if title else "Beyond Prices",
            "description": html.unescape(description.group(1).strip()) if description else "",
        })
        print(f"  page  {path}")
        for href in re.findall(r'href="([^"]+)"', body):
            href = href.replace(BASE, "")
            if href.lower().endswith(".pdf") and href.startswith("/"):
                pdfs.add(href)
            elif re.fullmatch(r"/monthly-memos/[^/]+/", href):
                queue.append(href)

    for href in sorted(pdfs):
        save("research/" + os.path.basename(href), get(urllib.parse.quote(href)))
        print(f"  pdf   {href}")

    data_path = None
    try:
        script = get("/performance.js").decode("utf-8", "replace")
        named = re.search(r"""fetch\(\s*['"]([^'"]+\.json)['"]""", script)
        data_path = named.group(1) if named else None
    except urllib.error.HTTPError:
        pass
    if data_path:
        data = get(data_path)
        json.loads(data)  # fail loudly here if it is not valid JSON
        save("data/performance.json", data)
        print(f"  data  {data_path}")
    else:
        print("  WARNING: could not find the performance data file; the charts will be empty.")

    save("site.json", json.dumps({"source": BASE, "pages": pages}, indent=2, ensure_ascii=False) + "\n")
    print(f"\nImported {len(pages)} pages and {len(pdfs)} PDFs into content/. Next:  python3 build.py")


if __name__ == "__main__":
    main()
