#!/usr/bin/env python3
"""publish.py - publish today's report (report.json) to an Agent Sites site.

Edit report.json, run `python3 publish.py`, get a live link. Standard library only.

  python3 publish.py                       # reads ./report.json
  python3 publish.py --dry-run             # build into ./out, no network
  AGENT_SITES_KEY=... python3 publish.py   # use your existing account; creates the site if missing
  python3 publish.py --save-key key.txt    # no key: one-call quickstart, key shown once

Keys: with AGENT_SITES_KEY set, the site (name from --name or "site_name" in report.json) is
created when missing and files are uploaded with conditional PUTs. Without a key the first run
uses POST /api/v1/quickstart (account + site + files in one call); the new api_key is printed
once (never stored unless --save-key FILE). The key is read only from the environment.
API base: env AGENT_SITES_API (default https://agentsites.org).

What one run does
  1. GET the file listing (with ETags) and reports.json (the site's own list of reports).
  2. Render reports/YYYY-MM-DD.html for the day, trim old days into monthly archive pages
     (--keep N), rebuild index.html, feed.xml, reports.json; upload style.css, favicon.png
     and reports.schema.json (from this folder) when they changed.
  3. Upload with conditional requests so nobody else's change is overwritten:
       new file -> If-None-Match: *     existing file / delete -> If-Match: <etag we read>
     On HTTP 412 it re-reads everything, rebuilds from the fresh state (the other writer's
     report is kept) and retries, at most --retries times.
  4. Running it twice with the same report.json writes nothing.

Exit codes: 0 ok, 2 invalid input/usage, 3 API or network error, 4 gave up after 412 conflicts.

File count (free tier: 200 files per site)
  total = 6 fixed files + (daily pages, at most --keep) + (one archive page per month with archived days)
  Fixed: index.html style.css favicon.png feed.xml reports.json reports.schema.json
  The projected total is checked against --max-files (default 200) before uploading.
"""
import argparse, base64, hashlib, html, json, os, re, sys, time, uuid, random
import urllib.request, urllib.error, urllib.parse
from html.parser import HTMLParser
from datetime import datetime, timezone

FIXED_FILES = 6
MAX_REPORT_BYTES = 300_000
FEED_ENTRIES = 20
DEFAULT_API = "https://agentsites.org"


class Conflict(Exception):
    pass


class Fatal(Exception):
    """API / network problem (exit 3)."""


class Invalid(Fatal):
    """Bad input or usage (exit 2)."""


class GaveUp(Fatal):
    """Repeated 412 conflicts (exit 4)."""


def log(*a):
    if LOG["v"]:
        print(*a, file=sys.stderr)


LOG = {"v": False}


# ---------------------------------------------------------------- storage backends
class ApiStore:
    def __init__(self, api, site, key):
        self.base = f"{api.rstrip('/')}/api/v1/sites/{site}"
        self.key = key

    def _req(self, method, url, data=None, headers=None, tries=4):
        h = {"Authorization": "Bearer " + self.key, "User-Agent": "agent-sites-publish-report/2.0"}
        h.update(headers or {})
        for i in range(tries):
            req = urllib.request.Request(url, data=data, method=method, headers=h)
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    return r.status, r.read(), dict(r.headers)
            except urllib.error.HTTPError as e:
                body = e.read()
                if e.code == 429 or e.code >= 500:
                    time.sleep(min(2 ** i, 8))
                    continue
                return e.code, body, dict(e.headers)
            except urllib.error.URLError:
                time.sleep(min(2 ** i, 8))
        raise Fatal("network/server error talking to " + url)

    def listing(self):
        st, body, _ = self._req("GET", self.base + "/files")
        if st != 200:
            raise Fatal(f"list files failed: {st} {body[:200]!r}")
        d = json.loads(body)
        return {p: d["etags"].get(p, "") for p in d["files"]}

    def get(self, path):
        st, body, _ = self._req("GET", f"{self.base}/files/{path}")
        if st == 404:
            return None
        if st != 200:
            raise Fatal(f"GET {path} failed: {st} {body[:200]!r}")
        d = json.loads(body)
        c = d["content"]
        if d.get("encoding") == "base64":
            c = base64.b64decode(c).decode("utf-8")
        return c, d.get("etag", "")

    def put(self, path, text, if_match=None, if_none_match=False):
        h = {"Content-Type": "application/octet-stream"}
        if if_match:
            h["If-Match"] = if_match
        if if_none_match:
            h["If-None-Match"] = "*"
        data = text if isinstance(text, bytes) else text.encode("utf-8")
        st, body, _ = self._req("PUT", f"{self.base}/files/{path}", data, h)
        cond = "If-Match " + if_match if if_match else "If-None-Match *"
        log(f"  PUT {path} [{cond}] -> {st}")
        if st == 412:
            raise Conflict(path)
        if st not in (200, 201):
            raise Fatal(f"PUT {path} failed: {st} {body[:300]!r}")
        return json.loads(body).get("etag", "")

    def delete(self, path, if_match):
        st, body, _ = self._req("DELETE", f"{self.base}/files/{path}", None, {"If-Match": if_match})
        log(f"  DELETE {path} [If-Match {if_match}] -> {st}")
        if st == 412:
            raise Conflict(path)
        if st not in (200, 204, 404):
            raise Fatal(f"DELETE {path} failed: {st} {body[:300]!r}")


class LocalStore:
    """Same interface on a folder; ETag = quoted md5, like the service."""

    def __init__(self, root):
        self.root = root
        os.makedirs(root, exist_ok=True)

    def _p(self, path):
        return os.path.join(self.root, *path.split("/"))

    def _etag(self, path):
        with open(self._p(path), "rb") as f:
            return '"' + hashlib.md5(f.read()).hexdigest() + '"'

    def listing(self):
        out = {}
        for d, _, fs in os.walk(self.root):
            for f in fs:
                rel = os.path.relpath(os.path.join(d, f), self.root).replace(os.sep, "/")
                out[rel] = self._etag(rel)
        return out

    def get(self, path):
        if not os.path.exists(self._p(path)):
            return None
        with open(self._p(path), encoding="utf-8") as f:
            return f.read(), self._etag(path)

    def put(self, path, text, if_match=None, if_none_match=False):
        exists = os.path.exists(self._p(path))
        if (if_none_match and exists) or (if_match and (not exists or self._etag(path) != if_match)):
            raise Conflict(path)
        os.makedirs(os.path.dirname(self._p(path)), exist_ok=True)
        with open(self._p(path), "wb") as f:
            f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
        log(f"  WRITE {path}")
        return self._etag(path)

    def delete(self, path, if_match):
        if os.path.exists(self._p(path)):
            if self._etag(path) != if_match:
                raise Conflict(path)
            os.remove(self._p(path))
            log(f"  DELETE {path}")


# ---------------------------------------------------------------- content: markdown + sanitizer
ALLOWED = {
    "p": [], "h2": [], "h3": [], "h4": [], "ul": [], "ol": [], "li": [], "strong": [], "em": [], "code": [],
    "pre": [], "blockquote": [], "br": [], "hr": [], "a": ["href"], "table": [], "thead": [], "tbody": [],
    "tr": [], "th": [], "td": [], "b": [], "i": [], "del": [], "sup": [], "sub": [],
}
VOID = {"br", "hr"}
DROP_CONTENT = {"script", "style", "iframe", "object", "embed", "frame", "frameset", "noscript", "template", "svg", "math", "head", "title"}


def safe_href(v):
    v = re.sub(r"[\x00-\x20]+", "", html.unescape(v or ""))
    m = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*):", v)
    if m and m.group(1).lower() not in ("http", "https", "mailto"):
        return None
    return v or None


class Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip, self.stack = [], 0, []

    def handle_starttag(self, tag, attrs):
        if tag in DROP_CONTENT:
            self.skip += 1
            return
        if self.skip or tag not in ALLOWED:
            return
        if tag == "h1":
            tag = "h2"
        a = ""
        for k, v in attrs:
            if k in ALLOWED[tag] and k == "href":
                h = safe_href(v)
                if h:
                    a += f' href="{html.escape(h, quote=True)}" rel="noopener"'
        self.out.append(f"<{tag}{a}>")
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in self.stack and tag not in VOID and tag not in DROP_CONTENT:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in DROP_CONTENT:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip or tag not in ALLOWED or tag in VOID:
            return
        if tag in self.stack:
            while self.stack:
                t = self.stack.pop()
                self.out.append(f"</{t}>")
                if t == tag:
                    break

    def handle_data(self, data):
        if not self.skip:
            self.out.append(html.escape(data, quote=False))

    def result(self):
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        return "".join(self.out)


def sanitize(src):
    # h1 is mapped to h2 (the page title is the h1)
    src = re.sub(r"<(/?)h1\b", r"<\1h2", src, flags=re.I)
    s = Sanitizer()
    s.feed(src)
    s.close()
    out = s.result().strip()
    # belt and braces: the free tier refuses these patterns anywhere in HTML/XML
    out = re.sub(r"\son[a-z]+\s*=", " ", out, flags=re.I)
    return out


def inline_md(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![*\w])\*([^*\n]+)\*(?!\w)", r"<em>\1</em>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', t)
    return t


def markdown(md):
    lines, out, i = md.replace("\r\n", "\n").split("\n"), [], 0
    while i < len(lines):
        ln = lines[i]
        if ln.strip().startswith("```"):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>" + html.escape("\n".join(buf), quote=False) + "</code></pre>")
        elif re.match(r"#{1,4}\s", ln):
            n = max(2, len(ln) - len(ln.lstrip("#")))
            out.append(f"<h{n}>{inline_md(ln.lstrip('#').strip())}</h{n}>")
            i += 1
        elif re.match(r"\s*([-*]|\d+\.)\s+", ln):
            tag = "ol" if re.match(r"\s*\d+\.", ln) else "ul"
            items = []
            while i < len(lines) and re.match(r"\s*([-*]|\d+\.)\s+", lines[i]):
                items.append(re.sub(r"^\s*([-*]|\d+\.)\s+", "", lines[i]))
                i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{inline_md(x)}</li>" for x in items) + f"</{tag}>")
        elif ln.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i].lstrip("> "))
                i += 1
            out.append("<blockquote><p>" + inline_md(" ".join(buf)) + "</p></blockquote>")
        elif not ln.strip():
            i += 1
        else:
            buf = []
            while i < len(lines) and lines[i].strip() and not re.match(r"(#{1,4}\s|```|>|\s*([-*]|\d+\.)\s+)", lines[i]):
                buf.append(lines[i].strip())
                i += 1
            out.append("<p>" + inline_md(" ".join(buf)) + "</p>")
    return "\n".join(out)


def text_of(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()


def title_from(src, fmt):
    if fmt == "markdown":
        m = re.search(r"^#\s+(.+)$", src, re.M)
    else:
        m = re.search(r"<h1[^>]*>(.*?)</h1>", src, re.I | re.S)
    return text_of(m.group(1)) if m else None


# ---------------------------------------------------------------- rendering
def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def esc(s):
    return html.escape(s, quote=True)


def head(state, title, desc, depth, canonical):
    up = "../" * depth
    s = state["site"]
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="article">
<meta property="og:url" content="{esc(canonical)}">
<link rel="canonical" href="{esc(canonical)}">
<link rel="icon" href="{up}favicon.png" type="image/png" sizes="48x48">
<link rel="alternate" type="application/atom+xml" title="{esc(s['title'])}" href="{up}feed.xml">
<link rel="stylesheet" href="{up}style.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
"""


def chrome_top(state, depth):
    s, up = state["site"], "../" * depth
    note = ""
    if s.get("note"):
        n = esc(s["note"])
        if s.get("note_url"):
            n = f'<a href="{esc(s["note_url"])}">{n}</a>'
        note = f'<p class="demo-note" role="note">{n}</p>\n'
    return f"""{note}<header class="site"><a class="brand" href="{up}index.html">{esc(s['title'])}</a>
<nav aria-label="Feeds"><ul><li><a href="{up}feed.xml">Atom feed</a></li><li><a href="{up}reports.json">JSON</a></li></ul></nav></header>
<main id="main">
"""


def chrome_bottom(state):
    return f"""</main>
<footer class="site"><p>Published on a schedule by an AI agent. Machine-readable: <a href="feed.xml">feed.xml</a>, <a href="reports.json">reports.json</a> (<a href="reports.schema.json">schema</a>).</p></footer>
</body>
</html>
"""


def fix_up(h, depth):
    # footer links are written relative to the root; adjust for nested pages
    return h if depth == 0 else re.sub(r'href="(feed\.xml|reports\.json|reports\.schema\.json)"', lambda m: f'href="{"../" * depth}{m.group(1)}"', h)


def render_day(state, r, body):
    s = state["site"]
    url = s["url"] + f"reports/{r['date']}.html"
    out = head(state, f"{r['title']} - {s['title']}", r["summary"], 1, url) + chrome_top(state, 1)
    out += f"""<article class="report">
<p class="meta"><a href="../index.html">All reports</a> &middot; <time datetime="{r['date']}">{r['date']}</time></p>
<h1>{esc(r['title'])}</h1>
<div class="body">
<!--body-->
{body}
<!--/body-->
</div>
<!--sha256:{r['sha256']}-->
</article>
"""
    return fix_up(out + chrome_bottom(state), 1)


def render_archive(state, month, items, bodies):
    s = state["site"]
    url = s["url"] + f"archive/{month}.html"
    title = f"Archive {month} - {s['title']}"
    out = head(state, title, f"Reports archived from {month}", 1, url) + chrome_top(state, 1)
    out += f'<p class="meta"><a href="../index.html">All reports</a></p>\n<h1>Archive {month}</h1>\n<p class="muted">{len(items)} report(s), newest first. Older daily pages were merged here to stay under the file limit.</p>\n'
    for r in items:
        out += f"""<section class="report" id="d-{r['date']}">
<h2><a href="#d-{r['date']}">{esc(r['title'])}</a></h2>
<p class="meta"><time datetime="{r['date']}">{r['date']}</time></p>
<div class="body">
<!--body-->
{bodies.get(r['date'], '<p>(body missing)</p>')}
<!--/body-->
</div>
</section>
"""
    return fix_up(out + chrome_bottom(state), 1)


def report_href(r):
    return (r["archive"] + "#d-" + r["date"]) if r.get("archive") else f"reports/{r['date']}.html"


def render_index(state):
    s = state["site"]
    reps = sorted(state["reports"], key=lambda r: r["date"], reverse=True)
    out = head(state, s["title"], s["description"], 0, s["url"]).replace('og:type" content="article"', 'og:type" content="website"') + chrome_top(state, 0)
    out += f'<h1>{esc(s["title"])}</h1>\n<p class="lead">{esc(s["description"])}</p>\n'
    if not reps:
        out += "<p>No reports yet.</p>\n"
    else:
        out += f'<p class="muted">Latest report: <a href="{report_href(reps[0])}">{reps[0]["date"]}</a>. {len(reps)} report(s) in total.</p>\n<h2>Reports</h2>\n<ol class="reports" reversed>\n'
        for r in reps:
            out += f'<li><time datetime="{r["date"]}">{r["date"]}</time> <a href="{report_href(r)}">{esc(r["title"])}</a><br><span class="muted">{esc(r["summary"])}</span></li>\n'
        out += "</ol>\n"
    if state["archives"]:
        out += '<h2>Archive</h2>\n<ul class="archives">\n'
        for a in sorted(state["archives"], key=lambda a: a["month"], reverse=True):
            out += f'<li><a href="{a["url"]}">{a["month"]}</a> <span class="muted">({a["count"]} reports)</span></li>\n'
        out += "</ul>\n"
    return out + chrome_bottom(state)


def x(s):
    return html.escape(s, quote=True)


def render_feed(state):
    s = state["site"]
    reps = sorted(state["reports"], key=lambda r: r["date"], reverse=True)[:FEED_ENTRIES]
    fid = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, s["url"] + "feed.xml"))
    out = f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
<title>{x(s['title'])}</title>
<subtitle>{x(s['description'])}</subtitle>
<id>{fid}</id>
<link rel="self" type="application/atom+xml" href="{x(s['url'] + 'feed.xml')}"/>
<link rel="alternate" type="text/html" href="{x(s['url'])}"/>
<updated>{state['updated']}</updated>
<author><name>{x(s['title'])}</name><uri>{x(s['url'])}</uri></author>
<generator>publish.py</generator>
"""
    for r in reps:
        link = s["url"] + report_href(r)
        out += f"""<entry>
<id>{x(s['url'] + 'reports/' + r['date'] + '.html')}</id>
<title>{x(r['title'])}</title>
<link rel="alternate" type="text/html" href="{x(link)}"/>
<published>{r['published']}</published>
<updated>{r['updated']}</updated>
<summary>{x(r['summary'])}</summary>
</entry>
"""
    return out + "</feed>\n"


def render_json(state):
    return json.dumps(state, indent=2, ensure_ascii=False) + "\n"


# ---------------------------------------------------------------- publisher
def extract_body(page):
    m = re.search(r"<!--body-->\n?(.*?)\n?<!--/body-->", page, re.S)
    return m.group(1) if m else None


def extract_sections(page):
    return {m.group(1): extract_body(m.group(2)) or "" for m in re.finditer(r'<section class="report" id="d-(\d{4}-\d\d-\d\d)">(.*?)</section>', page, re.S)}


def new_state(a):
    return {
        "version": 1,
        "site": {"title": a.title or "Scheduled reports", "description": a.description or "Reports published on a schedule by an agent.",
                 "url": a.site_url, "note": a.note or "", "note_url": a.note_url or ""},
        "updated": "1970-01-01T00:00:00Z", "reports": [], "archives": [],
    }


def months_of(state):
    return sorted({r["archive"][8:15] for r in state["reports"] if r.get("archive")})


class Publisher:
    def __init__(self, store, a):
        self.s, self.a = store, a
        self.race_done = a.simulate_race is None

    def build(self, date, title, summary, body, listing, jsn):
        a = self.a
        state = json.loads(jsn[0]) if jsn else new_state(a)
        if state.get("version") != 1:
            raise Invalid("reports.json on the site has an unknown version")
        site = state["site"]
        for k, v in (("title", a.title), ("description", a.description), ("note", a.note), ("note_url", a.note_url)):
            if v is not None:
                site[k] = v
        site["url"] = a.site_url
        sha = hashlib.sha256(body.encode()).hexdigest()
        reps = {r["date"]: r for r in state["reports"]}
        ops, deletes = {}, []  # path -> text
        r = reps.get(date)
        known = set(reps)
        changed = r is None or r["sha256"] != sha or r["title"] != title or r["summary"] != summary
        if r is None:
            now = now_utc()
            ts = now if date == now[:10] else date + "T06:00:00Z"
            r = {"date": date, "title": title, "summary": summary, "published": ts, "updated": ts, "sha256": sha,
                 "url": site["url"] + f"reports/{date}.html", "archive": None}
            reps[date] = r
        elif changed:
            now = now_utc()
            r.update(title=title, summary=summary, sha256=sha, updated=now if date == now[:10] else date + "T06:00:00Z")
            if r["updated"] < r["published"]:
                r["updated"] = r["published"]
        # Day page (only if the report is not archived already)
        bodies = {}
        if not r.get("archive"):
            page = render_day(state, r, body)
            p = f"reports/{date}.html"
            if p in listing and date not in known and not a.adopt:
                cur = self.s.get(p)
                m = re.search(r"<!--sha256:([0-9a-f]+)-->", cur[0]) if cur else None
                if not m or m.group(1) != sha:
                    raise Invalid(f"{p} exists but is not in reports.json (someone else's page?). Use --adopt to replace it.")
            ops[p] = page
        elif changed:
            raise Invalid(f"{date} is already archived; its report cannot be changed")
        state["reports"] = sorted(reps.values(), key=lambda x: x["date"])
        # Trim: the newest --keep day pages stay, older ones go into monthly archives
        live = sorted((x for x in state["reports"] if not x.get("archive")), key=lambda x: x["date"], reverse=True)
        moving = live[a.keep:] if a.keep else []
        by_month = {}
        for x_ in moving:
            by_month.setdefault(x_["date"][:7], []).append(x_)
        for month, items in by_month.items():
            ap = f"archive/{month}.html"
            existing = {}
            if ap in listing:
                cur = self.s.get(ap)
                existing = extract_sections(cur[0]) if cur else {}
            for x_ in items:
                if x_["date"] == date:
                    existing[x_["date"]] = body
                else:
                    cur = self.s.get(f"reports/{x_['date']}.html")
                    existing[x_["date"]] = (extract_body(cur[0]) if cur else None) or "<p>(body missing)</p>"
                x_["archive"] = ap
                x_["url"] = site["url"] + f"archive/{month}.html#d-{x_['date']}"
            bodies[month] = existing
        for month, existing in bodies.items():
            members = sorted((x_ for x_ in state["reports"] if x_.get("archive") == f"archive/{month}.html"), key=lambda x_: x_["date"], reverse=True)
            ops[f"archive/{month}.html"] = render_archive(state, month, members, existing)
        for x_ in moving:
            ops.pop(f"reports/{x_['date']}.html", None)
        # Delete every day page that is archived (also heals an earlier half-finished trim)
        for p in listing:
            m = re.fullmatch(r"reports/(\d{4}-\d\d-\d\d)\.html", p)
            if m and reps.get(m.group(1), {}).get("archive"):
                deletes.append(p)
        counts = {}
        for x_ in state["reports"]:
            if x_.get("archive"):
                counts[x_["archive"]] = counts.get(x_["archive"], 0) + 1
        state["archives"] = [{"month": k[8:15], "url": site["url"] + k, "count": v} for k, v in sorted(counts.items())]
        state["updated"] = max([x_["updated"] for x_ in state["reports"]] or ["1970-01-01T00:00:00Z"])
        for x_ in state["reports"]:
            x_["url"] = site["url"] + (f"archive/{x_['archive'][8:]}#d-{x_['date']}" if x_.get("archive") else f"reports/{x_['date']}.html")
        # Re-render archives (their sections reference titles from state; urls did not change)
        files = {"reports.json": render_json(state), "feed.xml": render_feed(state), "index.html": render_index(state)}
        total = len((set(listing) | set(ops) | set(files) | set(a.static)) - set(deletes))
        return state, ops, files, deletes, total

    def run(self, date, title, summary, body):
        a = self.a
        for attempt in range(1, a.retries + 2):
            listing = self.s.listing()
            cur = self.s.get("reports.json") if "reports.json" in listing else None
            state, ops, files, deletes, total = self.build(date, title, summary, body, listing, cur)
            if total > a.max_files:
                raise Invalid(f"projected file count {total} exceeds --max-files {a.max_files}; lower --keep")
            writes = {**a.static, **ops, **files}
            todo = {}
            for p, t in writes.items():  # skip files whose bytes are already what we would write
                if p in listing:
                    if p in a.static:
                        if listing[p].strip('"') in (hashlib.md5(t).hexdigest(), hashlib.sha256(t).hexdigest()[:32]):
                            continue
                    else:
                        c = cur[0] if (p == "reports.json" and cur) else (self.s.get(p) or ("", ""))[0]
                        if c == t:
                            continue
                todo[p] = t
            dels = [p for p in deletes]
            if not todo and not dels:
                print(f"{date}: nothing to change (already published); {total} files" if not a.dry_run else f"{date}: nothing to change in {a.out}/; {total} files; nothing uploaded")
                return
            if not self.race_done:
                self.race_done = True
                self.a.simulate_race_fn()
            try:
                # order: pages first, then reports.json, feed.xml, index.html last so links never dangle
                for p in sorted(todo, key=lambda p: (p in files, ["reports.json", "feed.xml", "index.html"].index(p) if p in files else 0, p not in a.static, p)):
                    if p in listing:
                        self.s.put(p, todo[p], if_match=listing[p])
                    else:
                        self.s.put(p, todo[p], if_none_match=True)
                for p in dels:
                    self.s.delete(p, listing[p])
            except Conflict as c:
                log(f"  412 on {c}: re-reading and merging (attempt {attempt} of {a.retries + 1})")
                time.sleep(random.uniform(0.2, 0.8) * attempt)
                continue
            if getattr(a, "quiet", False):
                return
            verb = "would publish, nothing uploaded" if a.dry_run else "published"
            print(f"{date}: {verb}; {total} files ({len(todo)} {'to write' if a.dry_run else 'written'}, {len(dels)} {'to delete' if a.dry_run else 'deleted'})" + (f" after {attempt} attempts" if attempt > 1 else ""))
            return
        raise GaveUp("gave up after repeated 412 conflicts; run again later")



class MemStore:
    """Empty site that records writes: used to build the first upload for POST /api/v1/quickstart."""

    def __init__(self):
        self.files = {}

    def listing(self):
        return {}

    def get(self, path):
        return None

    def put(self, path, text, if_match=None, if_none_match=False):
        self.files[path] = text
        return ""

    def delete(self, path, if_match):
        pass


# ---------------------------------------------------------------- input: report.json
HERE = os.path.dirname(os.path.abspath(__file__))
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
KNOWN = {"site_name", "site_title", "site_description", "note", "note_url", "date", "title", "summary",
         "format", "body", "sections", "keep"}


def load_report(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        raise Invalid(f"{path} not found (run from the template folder, or pass the file name)")
    except (ValueError, UnicodeDecodeError) as e:
        raise Invalid(f"{path} is not valid JSON: {e}")
    if not isinstance(d, dict):
        raise Invalid(f"{path}: top level must be an object")
    unknown = [k for k in d if k not in KNOWN and not k.startswith("_")]
    if unknown:
        raise Invalid(f"{path}: unknown field(s): {', '.join(unknown)} (allowed: {', '.join(sorted(KNOWN))}; keys starting with _ are comments)")
    for k in ("site_name", "site_title", "site_description", "note", "note_url", "date", "title", "summary", "format", "body"):
        if k in d and not isinstance(d[k], str):
            raise Invalid(f"{path}: {k} must be a string")
    if not d.get("title", "").strip():
        raise Invalid(f"{path}: title is required")
    if "date" in d and d["date"]:
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", d["date"]):
            raise Invalid(f"{path}: date must be YYYY-MM-DD")
        try:
            datetime.strptime(d["date"], "%Y-%m-%d")
        except ValueError:
            raise Invalid(f"{path}: date is not a real calendar date")
    if d.get("format", "markdown") not in ("markdown", "html"):
        raise Invalid(f"{path}: format must be markdown or html")
    secs = d.get("sections", [])
    if not isinstance(secs, list):
        raise Invalid(f"{path}: sections must be a list of {{heading, body}}")
    for i, sc in enumerate(secs):
        if not isinstance(sc, dict) or not isinstance(sc.get("heading", ""), str) or not isinstance(sc.get("body", ""), str) \
                or set(sc) - {"heading", "body"}:
            raise Invalid(f"{path}: sections[{i}] must be an object with string fields heading and body")
        if not sc.get("heading", "").strip() and not sc.get("body", "").strip():
            raise Invalid(f"{path}: sections[{i}] is empty")
    if not d.get("body", "").strip() and not secs:
        raise Invalid(f"{path}: give a body (markdown) and/or sections")
    if "keep" in d and (not isinstance(d["keep"], int) or isinstance(d["keep"], bool) or d["keep"] < 1):
        raise Invalid(f"{path}: keep must be an integer >= 1")
    if d.get("site_name") and not (3 <= len(d["site_name"]) <= 32 and NAME_RE.match(d["site_name"])):
        raise Invalid(f"{path}: site_name must be 3-32 chars: a-z, 0-9, single hyphens")
    return d


def report_body(d):
    """-> sanitised HTML body for the day page."""
    fmt = d.get("format", "markdown")
    parts = []
    if d.get("body", "").strip():
        parts.append(d["body"] if fmt == "html" else markdown(d["body"]))
    for sc in d.get("sections", []):
        if sc.get("heading", "").strip():
            parts.append(f"<h2>{html.escape(sc['heading'].strip(), quote=False)}</h2>")
        if sc.get("body", "").strip():
            parts.append(sc["body"] if fmt == "html" else markdown(sc["body"]))
    raw = "\n".join(parts)
    if len(raw.encode()) > MAX_REPORT_BYTES:
        raise Invalid("report is larger than 300 KB")
    body = sanitize(raw)
    if not body:
        raise Invalid("report is empty after sanitising")
    return body


def static_files(site_url):
    out = {}
    for n in ("style.css", "favicon.png", "reports.schema.json"):
        p = os.path.join(HERE, n)
        if not os.path.exists(p):
            raise Invalid(f"{n} is missing next to publish.py (re-download the template folder)")
        with open(p, "rb") as f:
            b = f.read()
        if n == "reports.schema.json":
            b = b.replace(b"https://YOUR-SITE.agentsites.org/", site_url.encode())
        out[n] = b
    return out


# ---------------------------------------------------------------- API helpers
def http_json(method, url, key=None, body=None, tries=3):
    h = {"User-Agent": "agent-sites-publish-report/2.0"}
    data = None
    if key:
        h["Authorization"] = "Bearer " + key
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    for i in range(tries):
        req = urllib.request.Request(url, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            raw = e.read()
            if e.code >= 500 and i < tries - 1:
                time.sleep(2 ** i)
                continue
            try:
                return e.code, json.loads(raw or b"{}")
            except ValueError:
                return e.code, {"raw": raw[:300].decode("utf-8", "replace")}
        except urllib.error.URLError as e:
            if i == tries - 1:
                raise Fatal(f"cannot reach {url}: {e.reason}")
            time.sleep(2 ** i)


def api_error(what, st, d):
    msg = d.get("message") or d.get("hint") or d.get("raw") or ""
    return Fatal(f"{what}: HTTP {st} {d.get('error', '')} {str(msg)[:200]}".strip())


def default_site_url(api, name):
    host = urllib.parse.urlparse(api).netloc
    host = host[4:] if host.startswith("www.") else host
    scheme = "https" if api.startswith("https") else "http"
    return f"{scheme}://{name}.{host}/"


def ensure_site(api, name, key):
    """Create the site if this account does not have it yet. Returns its URL (or None if unknown)."""
    st, d = http_json("GET", f"{api}/api/v1/sites", key)
    if st == 401:
        raise Fatal("AGENT_SITES_KEY was not accepted (HTTP 401). Check the key (it starts with as_).")
    if st != 200:
        raise api_error("listing your sites", st, d)
    if any(s.get("name") == name for s in d.get("sites", [])):
        return None
    st, d = http_json("POST", f"{api}/api/v1/sites", key, {"name": name})
    if st == 409:
        raise Fatal(f"the site name '{name}' is taken by someone else; choose another with --name")
    if st not in (200, 201):
        raise api_error(f"creating site '{name}'", st, d)
    print(f"created site {name}", file=sys.stderr)
    return d.get("url") or (d.get("site") or {}).get("url")


def quickstart_payload(files):
    out = {}
    for p, t in files.items():
        if isinstance(t, bytes):
            try:
                out[p] = t.decode("utf-8") if p.endswith((".css", ".json")) else {"base64": base64.b64encode(t).decode()}
            except UnicodeDecodeError:
                out[p] = {"base64": base64.b64encode(t).decode()}
        else:
            out[p] = t
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Publish today's report (report.json) to an Agent Sites site.")
    ap.add_argument("file", nargs="?", default=os.path.join(HERE, "report.json") if os.path.exists(os.path.join(HERE, "report.json")) else "report.json",
                    help="report JSON (default: report.json)")
    ap.add_argument("--name", help="site name (default: site_name in the JSON)")
    ap.add_argument("--site-url", help="override the public URL used in canonical links (default https://NAME.agentsites.org/)")
    ap.add_argument("--keep", type=int, help="keep this many daily pages, archive older ones monthly (default 30)")
    ap.add_argument("--max-files", type=int, default=200, help="refuse to exceed this many files (free tier: 200)")
    ap.add_argument("--retries", type=int, default=5, help="retries after a 412 (default 5)")
    ap.add_argument("--adopt", action="store_true", help="replace a day page that is not listed in reports.json")
    ap.add_argument("--dry-run", action="store_true", help="build into --out (default ./out), no network")
    ap.add_argument("--out", default="out", metavar="DIR", help="folder for --dry-run (default ./out)")
    ap.add_argument("--save-key", metavar="FILE", help="quickstart only: write the new api_key to FILE (mode 600)")
    ap.add_argument("--simulate-race", metavar="DATE", help=argparse.SUPPRESS)
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)
    LOG["v"] = a.verbose
    try:
        d = load_report(a.file)
        name = a.name or d.get("site_name")
        if not name and not a.dry_run:
            raise Invalid("no site name: set site_name in report.json or pass --name")
        if name and not (3 <= len(name) <= 32 and NAME_RE.match(name)):
            raise Invalid("site name must be 3-32 chars: a-z, 0-9, single hyphens")
        if name in ("your-site-name", "YOUR-SITE") and not a.dry_run:
            raise Invalid("replace site_name in report.json (or pass --name) with your own site name")
        a.keep = a.keep or d.get("keep") or 30
        if a.keep < 1:
            raise Invalid("--keep must be at least 1")
        api = os.environ.get("AGENT_SITES_API", "https://agentsites.org").rstrip("/")
        key = os.environ.get("AGENT_SITES_KEY") or None
        given_url = bool(a.site_url)
        a.site_url = a.site_url or (default_site_url(api, name) if name else "https://YOUR-SITE.agentsites.org/")
        if not a.site_url.endswith("/"):
            a.site_url += "/"
        date = d.get("date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        a.title = d.get("site_title") or "Scheduled reports"
        a.description = d.get("site_description") or "Reports published on a schedule by an agent."
        a.note, a.note_url = d.get("note"), d.get("note_url")
        title = d["title"].strip()
        body = report_body(d)
        summary = (d.get("summary") or "").strip()
        if not summary:
            m = re.search(r"<p>(.*?)</p>", body, re.S)
            summary = text_of(m.group(1))[:200] if m else title
        a.static = static_files(a.site_url)

        def run_with(store):
            pub = Publisher(store, a)
            if a.simulate_race:
                def race():
                    log(f"  [simulated] another writer publishes {a.simulate_race} now")
                    b = argparse.Namespace(**vars(a))
                    b.simulate_race = None
                    bd = sanitize(markdown("This report was written by a second writer while the first run was in progress."))
                    Publisher(store, b).run(a.simulate_race, f"Concurrent report {a.simulate_race}", "Written by a second writer while the first run was in progress.", bd)
                a.simulate_race_fn = race
            pub.run(date, title, summary, body)

        if a.dry_run:
            run_with(LocalStore(a.out))
            print(f"built in {a.out}/ (open {a.out}/index.html); nothing was uploaded")
            return 0
        if key:
            url = ensure_site(api, name, key)
            if not url and not given_url:  # existing site: keep the URL its own reports.json already uses
                try:
                    cur = ApiStore(api, name, key).get("reports.json")
                    url = json.loads(cur[0])["site"]["url"] if cur else None
                except (ValueError, KeyError, TypeError):
                    url = None
            if url and url != a.site_url and not given_url:
                a.site_url = url if url.endswith("/") else url + "/"
                a.static = static_files(a.site_url)
            run_with(ApiStore(api, name, key))
            print("live: " + (url or a.site_url))
            return 0
        # no key: one-call quickstart
        mem = MemStore()
        a.simulate_race = None
        a.quiet = True  # only the real upload prints the summary line
        run_with(mem)
        a.quiet = False
        files = {**a.static, **mem.files}
        st, r = http_json("POST", f"{api}/api/v1/quickstart", None, {"name": name, "files": quickstart_payload(files)})
        if st == 409:
            raise Fatal(f"the site name '{name}' is taken. If it is yours, set AGENT_SITES_KEY; otherwise choose another name (--name)")
        if st != 201:
            raise api_error("quickstart", st, r)
        site_url = (r.get("site") or {}).get("url") or a.site_url
        newkey = r.get("api_key", "")
        print("=" * 64, file=sys.stderr)
        print("NEW API KEY (shown once, save it now; you need it for the next run):", file=sys.stderr)
        print(newkey)
        print("Next time: export AGENT_SITES_KEY=<that key>; python3 publish.py", file=sys.stderr)
        print("=" * 64, file=sys.stderr)
        if a.save_key and newkey:
            fd = os.open(a.save_key, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(newkey + "\n")
            print(f"key saved to {a.save_key} (keep it private)", file=sys.stderr)
        if site_url != a.site_url and newkey:
            # canonical links used a guessed URL; rebuild once with the real one
            a.site_url = site_url
            a.static = static_files(site_url)
            run_with(ApiStore(api, name, newkey))
        else:
            print(f"{date}: published; {len(files)} files (created by quickstart)")
        print("live: " + site_url)
        return 0
    except GaveUp as e:
        print("error:", e, file=sys.stderr)
        return 4
    except Invalid as e:
        print("error:", e, file=sys.stderr)
        return 2
    except Fatal as e:
        print("error:", e, file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
