#!/usr/bin/env python3
"""build_privacy.py - turn privacy.json into one self-contained index.html (privacy policy page).

Stdlib only (Python 3.8+). No JavaScript is produced.
    python3 build_privacy.py                  # privacy.json -> index.html, blanks stay visible
    python3 build_privacy.py --check          # list what still needs a decision, write nothing
    python3 build_privacy.py --strict         # refuse to build while any [FILL IN] remains or the example banner is on
    python3 build_privacy.py --in other.json --out public/index.html

Every [FILL IN ...] in the JSON is shown on the page as a highlighted blank.
Lines marked "hint" are builder notes: shown in normal builds, left out by --strict.
Exit codes: 0 ok, 1 invalid JSON content, 2 cannot read file, 3 --strict refused.
"""
import argparse, json, re, sys
from html import escape

FILL = re.compile(r"\[FILL IN[^\]\n]*\]")
SKIP_KEYS = ("hint",)


class Invalid(Exception):
    pass


def need(cond, msg):
    if not cond:
        raise Invalid(msg)


def walk(node, path=""):
    """Yield (path, string) for every string in the JSON, except builder hints."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in SKIP_KEYS:
                continue
            yield from walk(v, "%s.%s" % (path, k) if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, "%s[%d]" % (path, i))
    elif isinstance(node, str):
        yield path, node


def problems(d, strict_banner):
    """Everything that still needs a human decision: [FILL IN] text, undecided options, the example banner."""
    out = []
    for p, t in walk(d):
        for m in FILL.findall(t):
            out.append("%s: %s" % (p, m))
    for si, sec in enumerate(d.get("sections", [])):
        for oi, o in enumerate(sec.get("options", [])):
            if isinstance(o, dict) and o.get("keep") is None:
                out.append("sections[%d].options[%d].keep: undecided (set true to keep this statement, false to drop it)" % (si, oi))
    if strict_banner and (d.get("banner") or {}).get("show", False):
        out.append("banner.show: the 'Example template, not legal advice' banner is still on (set banner.show to false when you have reviewed the page yourself)")
    return out


# ---- text helpers -------------------------------------------------------------
def defuse(t):
    t = re.sub(r"(?i)javascript:", lambda m: m.group(0)[:-1] + "&#58;", t)
    t = re.sub(r"(?i)\b(on[a-z]{3,})(\s*)=", lambda m: m.group(1) + m.group(2) + "&#61;", t)
    return t


def esc(t):
    return defuse(escape(t, quote=True))


def mark(t):
    """Escape, then show every [FILL IN ...] as a visible highlighted blank."""
    e = esc(t)
    return FILL.sub(lambda m: '<mark class="fill">%s</mark>' % m.group(0), e)


def inline(t):
    parts = re.split(r"(`[^`\n]+`)", t)
    res = []
    for p in parts:
        if len(p) > 2 and p[0] == "`" and p[-1] == "`":
            res.append("<code>%s</code>" % esc(p[1:-1]))
        else:
            e = mark(p)
            e = re.sub(r"\[([^\]\n]+)\]\((https?://[^\s)]+)\)", lambda m: '<a href="%s">%s</a>' % (m.group(2), m.group(1)), e)
            res.append(e)
    return "".join(res)


def paras(t):
    return "\n".join("<p>%s</p>" % inline(p.strip()) for p in re.split(r"\n\s*\n", t) if p.strip())


def link(label, url):
    """A real link when the URL is usable, a visible blank when it is not filled in yet."""
    if re.match(r"^(https?://[^\s\"'<>]+|mailto:[^\s\"'<>]+|[A-Za-z0-9_./#-]+)$", url or "") and "[FILL IN" not in url:
        return '<a href="%s">%s</a>' % (esc(url), inline(label))
    return '<span class="nolink">%s <mark class="fill">%s</mark></span>' % (inline(label), esc(url) if url else "[FILL IN: link]")


CSS = """:root{--bg:#fff;--surface:#f4f6fb;--text:#16181d;--muted:#4f5766;--border:#d3d9e6;--accent:#1d4aa8;--accent-text:#fff;--fill-bg:#fff1b8;--fill-fg:#5c3d00;--fill-b:#b57a00;--hint:#eef2fb;--max:46rem;--font:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;--mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
@media (prefers-color-scheme:dark){:root{--bg:#12141a;--surface:#1b1e27;--text:#e9ecf3;--muted:#a9b1c1;--border:#323849;--accent:#8fb0ff;--accent-text:#0b1020;--fill-bg:#4a3600;--fill-fg:#ffe9a8;--fill-b:#e0a526;--hint:#1a2133}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--text);font:1rem/1.65 var(--font)}
.skip{position:absolute;left:-999px;top:0;background:var(--accent);color:var(--accent-text);padding:.5rem 1rem;z-index:9}
.skip:focus{left:0}
a{color:var(--accent);text-underline-offset:2px}
a:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.banner{margin:0;padding:.6rem 1.25rem;background:var(--surface);border-bottom:1px solid var(--border);text-align:center;font-size:.95rem}
.banner.example{background:var(--fill-bg);color:var(--fill-fg);border-bottom:2px solid var(--fill-b);font-weight:600}
main,header.top,footer{max-width:var(--max);margin:0 auto;padding-left:1.25rem;padding-right:1.25rem}
header.top{padding-top:1.5rem}
main{padding-bottom:2rem}
h1{font-size:clamp(1.7rem,6vw,2.5rem);line-height:1.15;margin:.2em 0 .4em;overflow-wrap:anywhere}
h2{font-size:1.35rem;margin:2rem 0 .6rem;padding-top:.5rem;border-top:1px solid var(--border)}
h3{font-size:1.1rem;margin:1rem 0 .3rem}
.lead{font-size:1.12rem;color:var(--muted);margin:0 0 1rem}
mark.fill{background:var(--fill-bg);color:var(--fill-fg);border:1px dashed var(--fill-b);border-radius:4px;padding:0 .3em;font-weight:600;overflow-wrap:anywhere}
.nolink{overflow-wrap:anywhere}
nav.toc{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:.8rem 1.1rem;margin:1.2rem 0}
nav.toc h2{font-size:1.05rem;margin:0 0 .3rem;padding:0;border:0}
nav.toc ul{margin:.2rem 0;padding-left:1.3rem}
nav.toc li{margin:.25rem 0}
dl.fields{display:grid;grid-template-columns:max-content 1fr;gap:.3rem 1rem;margin:.8rem 0;padding:.9rem 1rem;background:var(--surface);border:1px solid var(--border);border-radius:10px}
dl.fields dt{font-weight:600}
dl.fields dd{margin:0;overflow-wrap:anywhere}
ul.options{padding-left:1.3rem}
ul.options li{margin:.5rem 0}
ul.options li.undecided{list-style:none;margin-left:-1.3rem;padding:.5rem .7rem;border:1px dashed var(--fill-b);border-radius:8px;background:var(--surface)}
.hint{margin:.8rem 0;padding:.6rem .9rem;border:1px dashed var(--muted);border-radius:8px;background:var(--hint);font-size:.92rem;color:var(--muted)}
.hint strong{display:block;font-size:.8rem;text-transform:uppercase;letter-spacing:.05em}
dl.faq dt{font-weight:700;margin-top:1rem}
dl.faq dd{margin:.2rem 0 0}
ul.links{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:.6rem}
ul.links li{margin:0}
ul.links a,ul.links .nolink{display:inline-block;padding:.5rem .9rem;border:1.5px solid var(--accent);border-radius:8px;text-decoration:none;font-weight:600}
ul.links .nolink{border-color:var(--fill-b)}
.shots{display:grid;grid-template-columns:repeat(auto-fit,minmax(10rem,1fr));gap:1rem;margin:.8rem 0}
.shots figure{margin:0}
.shots img,.shots .ph{display:flex;align-items:center;justify-content:center;width:100%;aspect-ratio:9/16;max-height:22rem;object-fit:contain;border:2px dashed var(--fill-b);border-radius:10px;background:var(--surface);padding:.6rem;text-align:center}
.shots img{border:1px solid var(--border);padding:0}
.shots figcaption{font-size:.85rem;color:var(--muted);margin-top:.3rem}
footer{border-top:1px solid var(--border);padding-top:1rem;padding-bottom:2.5rem;color:var(--muted);font-size:.92rem}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
@media (max-width:520px){main,header.top,footer{padding-left:.9rem;padding-right:.9rem}dl.fields{grid-template-columns:1fr;gap:0}dl.fields dd{margin-bottom:.6rem}}
@media print{
@page{margin:16mm}
:root{--bg:#fff;--surface:#fff;--text:#000;--muted:#333;--border:#999;--accent:#000;--hint:#fff;--fill-bg:#fff;--fill-fg:#000;--fill-b:#000}
body{font-size:11pt;line-height:1.45}
.skip,nav.toc{display:none}
.banner{background:#fff;text-align:left;padding:0 0 .4rem;border-bottom:1px solid #000}
main,header.top,footer{max-width:none;padding-left:0;padding-right:0}
a{color:#000;text-decoration:underline}
main a[href^="http"]::after{content:" (" attr(href) ")";font-size:.85em;overflow-wrap:anywhere}
h2,h3{break-after:avoid}
section,dl.fields,.shots figure{break-inside:avoid}
ul.links{display:block}ul.links li{margin:.3rem 0}
ul.links a,ul.links .nolink{border:0;padding:0}
}"""


def render_section(sec, strict):
    sid = sec["id"]
    o = ['<section id="%s" aria-labelledby="%s-h"><h2 id="%s-h">%s</h2>' % (esc(sid), esc(sid), esc(sid), mark(sec["heading"]))]
    if sec.get("hint") and not strict:
        o.append('<div class="hint" role="note"><strong>Builder note (left out by --strict)</strong>%s</div>' % paras(sec["hint"]))
    if sec.get("text"):
        o.append(paras(sec["text"]))
    if sec.get("fields"):
        o.append('<dl class="fields">')
        for f in sec["fields"]:
            o.append("<dt>%s</dt><dd>%s</dd>" % (inline(f["label"]), inline(f["value"])))
        o.append("</dl>")
    if sec.get("options"):
        if sec.get("options_intro"):
            o.append(paras(sec["options_intro"]))
        o.append('<ul class="options">')
        for op in sec["options"]:
            k = op.get("keep")
            if k is False:
                continue
            if k is None:
                o.append('<li class="undecided"><mark class="fill">[FILL IN: keep or delete this option, it is not a statement yet]</mark> %s</li>' % inline(op["text"]))
            else:
                o.append("<li>%s</li>" % inline(op["text"]))
        o.append("</ul>")
    if sec.get("list"):
        o.append("<ul>%s</ul>" % "".join("<li>%s</li>" % inline(x) for x in sec["list"]))
    if sec.get("faq"):
        o.append('<dl class="faq">')
        for q in sec["faq"]:
            o.append("<dt>%s</dt><dd>%s</dd>" % (inline(q["q"]), inline(q["a"])))
        o.append("</dl>")
    if sec.get("screenshots"):
        o.append('<div class="shots">')
        for i, s in enumerate(sec["screenshots"], 1):
            cap = inline(s.get("caption", ""))
            if s.get("src"):
                o.append('<figure><img src="%s" alt="%s" loading="lazy"><figcaption>%s</figcaption></figure>' % (esc(s["src"]), esc(s.get("alt", "")), cap))
            else:
                o.append('<figure><div class="ph" role="img" aria-label="Screenshot placeholder %d"><mark class="fill">[FILL IN: screenshot %d, upload an image and set its src]</mark></div><figcaption>%s</figcaption></figure>' % (i, i, cap))
        o.append("</div>")
    if sec.get("links"):
        o.append('<ul class="links">%s</ul>' % "".join("<li>%s</li>" % link(l["label"], l.get("url", "")) for l in sec["links"]))
    o.append("</section>")
    return "\n".join(o)


def validate(d, required, script):
    need(isinstance(d, dict), "top level of the JSON must be an object")
    for k in ("title", "heading"):
        need(isinstance(d.get(k), str) and d[k].strip(), "missing required field '%s'" % k)
    need(isinstance(d.get("sections"), list) and d["sections"], "sections must be a non-empty list")
    seen = set()
    for i, s in enumerate(d["sections"]):
        w = "sections[%d]" % i
        need(isinstance(s, dict), w + " must be an object")
        need(re.match(r"^[a-z0-9-]{1,40}$", str(s.get("id", ""))), w + ".id must be lowercase letters, digits and hyphens")
        need(s["id"] not in seen, w + ": duplicate id " + s["id"])
        seen.add(s["id"])
        need(isinstance(s.get("heading"), str) and s["heading"].strip(), w + ".heading is required")
        for key, kind, sub in (("fields", dict, ("label", "value")), ("options", dict, ("text",)), ("faq", dict, ("q", "a")), ("links", dict, ("label",)), ("screenshots", dict, ())):
            for j, x in enumerate(s.get(key, [])):
                need(isinstance(x, kind), "%s.%s[%d] must be an object" % (w, key, j))
                for sk in sub:
                    need(isinstance(x.get(sk), str), "%s.%s[%d].%s must be a string" % (w, key, j, sk))
        for j, x in enumerate(s.get("links", [])):
            u = x.get("url", "")
            need(isinstance(u, str) and ("[FILL IN" in u or not re.search(r"[\s\"'<>]", u)), "%s.links[%d].url must be a plain URL or [FILL IN]" % (w, j))
            need("[FILL IN" in u or not u or re.match(r"^(https://|http://|mailto:|[A-Za-z0-9_./#-]+$)", u), "%s.links[%d].url must start with https://, http://, mailto: or be a relative path" % (w, j))
        for j, x in enumerate(s.get("screenshots", [])):
            u = x.get("src", "")
            need(not u or re.match(r"^[A-Za-z0-9_./-]+$", u) or re.match(r"^https://[^\s\"'<>]+$", u), "%s.screenshots[%d].src must be a file name or https URL" % (w, j))
    return sorted(set(required) - seen)


def build(d, strict):
    o = []
    a = o.append
    lang = d.get("language", "en")
    need(re.match(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$", lang), "language must look like en or en-GB")
    desc = d.get("description", "")
    a('<!doctype html>\n<html lang="%s">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">' % esc(lang))
    a("<title>%s</title>" % esc(d["title"]))
    if desc:
        a('<meta name="description" content="%s">' % esc(desc))
    a('<meta property="og:title" content="%s">\n<meta property="og:type" content="website">' % esc(d["title"]))
    if desc:
        a('<meta property="og:description" content="%s">' % esc(desc))
    if d.get("site_url") and "[FILL IN" not in d["site_url"]:
        a('<meta property="og:url" content="%s">\n<link rel="canonical" href="%s">' % (esc(d["site_url"]), esc(d["site_url"])))
    a('<meta name="color-scheme" content="light dark">\n<link rel="icon" href="favicon.png" type="image/png" sizes="48x48">')
    a("<style>\n%s\n</style>\n</head>\n<body>" % CSS)
    a('<a class="skip" href="#main">Skip to the content</a>')
    b = d.get("banner") or {}
    if b.get("show"):
        a('<p class="banner example" role="note">%s</p>' % inline(b.get("text") or "Example template, not legal advice"))
    n = d.get("notice") or {}
    if n.get("text"):
        t = esc(n["text"])
        a('<p class="banner">%s</p>' % (('<a href="%s">%s</a>' % (esc(n["url"]), t)) if n.get("url") else t))
    a('<header class="top">\n<h1>%s</h1>' % mark(d["heading"]))
    if d.get("intro"):
        a('<p class="lead">%s</p>' % inline(d["intro"]))
    if d.get("updated"):
        a('<p><strong>Last updated:</strong> %s</p>' % inline(d["updated"]))
    a("</header>")
    secs = d["sections"]
    if d.get("toc", True) and len(secs) > 3:
        a('<nav class="toc" aria-labelledby="toc-h" style="max-width:var(--max);margin-left:auto;margin-right:auto"><h2 id="toc-h">On this page</h2>\n<ul>%s</ul></nav>' % "".join('<li><a href="#%s">%s</a></li>' % (esc(s["id"]), mark(s["heading"])) for s in secs))
    a('<main id="main">')
    for s in secs:
        a(render_section(s, strict))
    a("</main>")
    if d.get("footer"):
        a("<footer>%s</footer>" % paras(d["footer"]))
    a("</body>\n</html>")
    return "\n".join(o) + "\n"


def final_check(html):
    low = html.lower()
    for pat, name in ((r"<script", "a script tag"), (r"<iframe", "an iframe"), (r"javascript:", "a javascript: URL"), (r"<[a-z][^>]*\son[a-z]+\s*=", "an inline event handler")):
        if re.search(pat, low):
            raise Invalid("output contains %s; the free tier would refuse it" % name)


def main(argv, script, default_in, required, banner_rule):
    ap = argparse.ArgumentParser(description="Build index.html from %s" % default_in)
    ap.add_argument("--in", dest="src", default=default_in)
    ap.add_argument("--out", default="index.html")
    ap.add_argument("--check", action="store_true", help="validate and list what is still [FILL IN]; write nothing")
    ap.add_argument("--strict", action="store_true", help="refuse to build while any [FILL IN] or undecided option remains%s" % (" or the example banner is on" if banner_rule else ""))
    a = ap.parse_args(argv)
    try:
        with open(a.src, encoding="utf-8") as f:
            d = json.load(f)
    except OSError as e:
        print("error: cannot read %s: %s" % (a.src, e), file=sys.stderr)
        return 2
    except ValueError as e:
        print("error: %s is not valid JSON: %s" % (a.src, e), file=sys.stderr)
        return 2
    try:
        missing = validate(d, required, script)
        todo = problems(d, banner_rule)
        if a.strict:
            errs = ["required section missing: %s" % m for m in missing] + todo
            if errs:
                print("%s: --strict refused to build, %d item(s) need a decision:" % (script, len(errs)), file=sys.stderr)
                for e in errs:
                    print("  - " + e, file=sys.stderr)
                return 3
        html = build(d, a.strict)
        final_check(html)
    except Invalid as e:
        print("error: %s" % e, file=sys.stderr)
        return 1
    for m in missing:
        print("warning: required section '%s' is missing (--strict will refuse)" % m, file=sys.stderr)
    if a.check:
        print("ok: %s is valid; %d item(s) still need a decision" % (a.src, len(todo)))
        for t in todo:
            print("  - " + t)
        return 0
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    print("wrote %s (%d bytes, %d item(s) still marked [FILL IN] or undecided%s)" % (a.out, len(html.encode("utf-8")), len(todo), "" if not a.strict else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], "build_privacy.py", "privacy.json", ['developer', 'contact', 'data-collected', 'data-use', 'sharing', 'retention', 'deletion', 'children', 'changes'], True))
