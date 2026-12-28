#!/usr/bin/env python3
"""publish.py - edit audit.json, run `python3 publish.py`, get a live link.

Standard library only. Reads audit.json, validates it, builds index.html, then
publishes the site on Agent Sites (https://agentsites.org):
  - with env AGENT_SITES_KEY: creates the site if missing and uploads with
    ETag-safe PUTs (If-None-Match: * for new files, If-Match for changed ones);
  - without a key: one POST /api/v1/quickstart (account + site + files). The
    api_key is printed ONCE; it is never written to disk unless --save-key FILE.

Options
  --name NAME       site name (3-32 chars a-z 0-9 -); else JSON "site_name"; else a random one
  --dry-run         build into ./out, no network
  --save-key FILE   write a new api_key to FILE (mode 600); only used with quickstart
  --json FILE       other input than audit.json
Environment: AGENT_SITES_KEY (existing key), AGENT_SITES_API (default https://agentsites.org)
Exit codes: 0 ok, 1 invalid input, 2 file error, 3 network or API error.
No JavaScript in the output; every value is escaped.
"""
import argparse, base64, hashlib, os, secrets, sys, urllib.error, urllib.parse, urllib.request
import html, json, re

SEVS = ["critical", "high", "medium", "low", "info"]


def validate(v, s, path="$"):
    """Tiny JSON Schema subset: type, enum, pattern, minLength, maxLength,
    minimum, maxItems, required, properties, additionalProperties:false, items."""
    errs = []
    t = s.get("type")
    ok = {"object": dict, "array": list, "string": str, "boolean": bool}.get(t)
    if t == "integer":
        ok = int
    if ok and (not isinstance(v, ok) or (t == "integer" and isinstance(v, bool))):
        return ["%s: expected %s" % (path, t)]
    if "enum" in s and v not in s["enum"]:
        errs.append("%s: must be one of %s" % (path, ", ".join(s["enum"])))
    if t == "string":
        if len(v) < s.get("minLength", 0):
            errs.append("%s: must not be empty" % path)
        if len(v) > s.get("maxLength", 10**9):
            errs.append("%s: longer than %d characters" % (path, s["maxLength"]))
        if "pattern" in s and not re.search(s["pattern"], v):
            errs.append("%s: does not match %s" % (path, s["pattern"]))
    if t == "integer" and v < s.get("minimum", v):
        errs.append("%s: must be >= %d" % (path, s["minimum"]))
    if t == "array":
        if len(v) > s.get("maxItems", 10**9):
            errs.append("%s: more than %d items" % (path, s["maxItems"]))
        for i, x in enumerate(v):
            errs += validate(x, s.get("items", {}), "%s[%d]" % (path, i))
    if t == "object":
        props = s.get("properties", {})
        for k in s.get("required", []):
            if k not in v:
                errs.append("%s: missing required field '%s'" % (path, k))
        for k, x in v.items():
            if k in props:
                errs += validate(x, props[k], "%s.%s" % (path, k))
            elif s.get("additionalProperties") is False:
                errs.append("%s: unknown field '%s'" % (path, k))
    return errs


def e(x):
    return html.escape(str(x), quote=True)


URL = re.compile(r"https?://(?:[^\s<>\"'&]|&amp;)+")


def rich(text):
    """Escape, then turn blank-line separated text into <p> and http(s) URLs into links."""
    out = []
    for para in re.split(r"\n\s*\n", text.strip()):
        t = e(para.strip()).replace("\n", "<br>")
        t = URL.sub(lambda m: '<a class="url" href="%s" rel="noopener">%s</a>' % (m.group(0), m.group(0)), t)
        out.append("<p>%s</p>" % t)
    return "\n".join(out)


def build(d, css_inline=None, here="."):
    counts = {k: 0 for k in SEVS}
    for f in d["findings"]:
        counts[f["severity"]] += 1
    desc = " ".join(d["summary"].split())
    if len(desc) > 200:
        desc = desc[:197].rstrip() + "..."
    title = e(d["title"])
    sample = d.get("sample")
    note = ('<p class="demo-note" role="note"><strong>Demo made by Agent Sites.</strong> Sample content, not a real audit. '
            '<a href="https://agentsites.org">agentsites.org</a></p>\n') if sample else ""
    css = ("<style>\n%s\n</style>" % css_inline) if css_inline is not None else '<link rel="stylesheet" href="style.css">'
    cnt = "".join(
        '<li class="sev-%s"><span class="n">%d</span> <span class="l">%s</span></li>' % (k, counts[k], k.capitalize())
        for k in SEVS)
    toc = "".join(
        '<li><a href="#%s"><span class="fid">%s</span> %s</a> <span class="badge sev-%s">%s</span></li>'
        % (e("f-" + f["id"]), e(f["id"]), e(f["title"]), f["severity"], f["severity"].capitalize())
        for f in d["findings"]) or "<li>No findings.</li>"
    arts = []
    for f in d["findings"]:
        arts.append(
            '<article class="finding sev-%s" id="%s" aria-labelledby="%s-h">\n'
            '<h3 id="%s-h"><span class="fid">%s</span> %s</h3>\n'
            '<p class="tags"><span class="badge sev-%s">Severity: %s</span> <span class="badge status">Status: %s</span></p>\n'
            '<h4>Evidence</h4>\n%s\n<h4>Recommendation</h4>\n%s\n</article>'
            % (f["severity"], e("f-" + f["id"]), e("f-" + f["id"]), e("f-" + f["id"]), e(f["id"]), e(f["title"]),
               f["severity"], f["severity"].capitalize(), e(f["status"]), rich(f["evidence"]), rich(f["recommendation"])))
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:type" content="article">
<link rel="icon" href="favicon.png" type="image/png" sizes="48x48">
<link rel="alternate" type="application/json" href="audit.json" title="Audit data (JSON)">
{css}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{note}<header class="site"><p class="brand">Audit report</p>
<nav aria-label="Page sections"><ul><li><a href="#summary">Summary</a></li><li><a href="#findings">Findings</a></li><li><a href="#method">Method</a></li><li><a href="#limitations">Limitations</a></li></ul></nav></header>
<main id="main">
<h1>{title}</h1>
<dl class="meta">
<div><dt>Subject</dt><dd>{subject}</dd></div>
<div><dt>Date</dt><dd><time datetime="{date}">{date}</time></dd></div>
<div><dt>Auditor</dt><dd>{auditor}</dd></div>
</dl>
<section aria-labelledby="scope-h"><h2 id="scope-h">Scope</h2>
{scope}
</section>
<section id="summary" aria-labelledby="summary-h"><h2 id="summary-h">Summary</h2>
{summary}
<h3 class="visually-hidden">Findings by severity</h3>
<ul class="counts" aria-label="Findings by severity">{cnt}</ul>
<p class="muted">{total} finding(s) in total.</p>
</section>
<section id="findings" aria-labelledby="findings-h"><h2 id="findings-h">Findings</h2>
<ol class="toc" aria-label="Finding index">{toc}</ol>
{arts}
</section>
<section id="method" aria-labelledby="method-h"><h2 id="method-h">Method</h2>
{method}
</section>
<section id="limitations" aria-labelledby="limitations-h"><h2 id="limitations-h">Limitations</h2>
{limitations}
</section>
</main>
<footer class="site"><p>Machine-readable data: <a href="audit.json">audit.json</a> (<a href="audit.schema.json">schema</a>). Generated by build_audit.py from that file; all text is escaped; this page uses no JavaScript.</p></footer>
</body>
</html>
""".format(title=title, desc=e(desc), css=css, note=note, subject=e(d["subject"]), date=e(d["date"]),
           auditor=e(d["auditor"]), scope=rich(d["scope"]), summary=rich(d["summary"]), cnt=cnt,
           total=len(d["findings"]), toc=toc, arts="\n".join(arts), method=rich(d["method"]),
           limitations=rich(d["limitations"]))



HERE = os.path.dirname(os.path.abspath(__file__))
# Files uploaded as they are, next to the generated index.html.
STATIC = ["style.css", "favicon.png", "audit.schema.json"]
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


class Fail(Exception):
    def __init__(self, msg, code):
        Exception.__init__(self, msg)
        self.code = code


def load_and_check(path):
    try:
        data = json.load(open(path, encoding="utf-8"))
        schema = json.load(open(os.path.join(HERE, "audit.schema.json"), encoding="utf-8"))
    except (OSError, ValueError) as ex:
        raise Fail("cannot read input: %s" % ex, 2)
    errs = validate(data, schema) if isinstance(data, dict) else ["$: expected object"]
    if not errs:
        ids = [f["id"] for f in data["findings"]]
        errs += ["duplicate finding id '%s'" % i for i in sorted({i for i in ids if ids.count(i) > 1})]
        sc = data.get("severity_counts")
        if sc is not None:
            real = {k: sum(1 for f in data["findings"] if f["severity"] == k) for k in SEVS}
            errs += ["severity_counts.%s is %d but findings contain %d" % (k, sc.get(k, 0), real[k])
                     for k in SEVS if sc.get(k, 0) != real[k]]
    if errs:
        raise Fail("%s is not valid:\n  - %s" % (path, "\n  - ".join(errs)), 1)
    return data


def collect_files(data, jpath):
    """name -> bytes for everything that goes on the site."""
    files = {"index.html": build(data).encode("utf-8")}
    for n in STATIC:
        try:
            files[n] = open(os.path.join(HERE, n), "rb").read()
        except OSError as ex:
            raise Fail("missing file %s: %s" % (n, ex), 2)
    # the data itself, so agents can fetch it at /audit.json
    try:
        files["audit.json"] = open(jpath, "rb").read()
    except OSError as ex:
        raise Fail("cannot read %s: %s" % (jpath, ex), 2)
    return files


def api(base, method, path, key=None, body=None, raw=None, headers=None):
    h = {"User-Agent": "agent-sites-template-publish/1"}
    h.update(headers or {})
    if key:
        h["Authorization"] = "Bearer " + key
    data = raw
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(base.rstrip("/") + path, data=data, method=method, headers=h)
    try:
        r = urllib.request.urlopen(req, timeout=30)
    except urllib.error.HTTPError as ex:
        r = ex
    except (urllib.error.URLError, OSError) as ex:
        raise Fail("cannot reach %s: %s" % (base, getattr(ex, "reason", ex)), 3)
    txt = r.read().decode("utf-8", "replace")
    try:
        js = json.loads(txt)
    except ValueError:
        js = None
    return r.status, js, txt


def apierr(what, st, js, txt):
    msg = (js or {}).get("message") or (js or {}).get("error") or txt[:200]
    hint = (js or {}).get("hint")
    return Fail("%s failed (HTTP %d): %s%s" % (what, st, msg, (" - " + hint) if hint else ""), 3)


def b64(b):
    return {"base64": base64.b64encode(b).decode()}


def publish_key(base, key, name, files):
    # 404 on the file list means "not your site or no such site" (the API does not say which).
    st, js, txt = api(base, "GET", "/api/v1/sites/%s/files" % name, key)
    url = None
    if st == 200:
        print("site %s exists and is yours; updating" % name)
    elif st == 404:
        st, js, txt = api(base, "POST", "/api/v1/sites", key, body={"name": name})
        if st in (200, 201):
            url = (js or {}).get("url")
            print("created site %s" % name)
        elif st == 409:
            raise Fail("site name '%s' is taken by another account; choose another with --name" % name, 3)
        else:
            raise apierr("creating site", st, js, txt)
    else:
        raise apierr("checking site", st, js, txt)
    st, js, txt = api(base, "GET", "/api/v1/sites/%s/files" % name, key)
    etags = (js or {}).get("etags") or {} if st == 200 else {}
    for rel in sorted(files):
        body = files[rel]
        if rel in etags:
            hd = {"If-Match": etags[rel]}
        else:
            hd = {"If-None-Match": "*"}
        st, js, txt = api(base, "PUT", "/api/v1/sites/%s/files/%s" % (name, rel), key, raw=body, headers=hd)
        if st == 412:
            # the file changed under us (or an earlier try landed): accept if identical, else stop
            s3, j3, _ = api(base, "GET", "/api/v1/sites/%s/files/%s" % (name, rel), key)
            if s3 == 200 and j3 and j3.get("etag") == '"%s"' % hashlib.md5(body).hexdigest():
                print("  %-20s unchanged" % rel)
                continue
            raise Fail("%s was changed by someone else while publishing (HTTP 412); not overwriting. Re-run to retry." % rel, 3)
        if st not in (200, 201):
            raise apierr("uploading " + rel, st, js, txt)
        print("  %-20s %d bytes" % (rel, len(body)))
    # An existing site's URL is not returned by the API; it is https://NAME.<API host>/.
    return url or "https://%s.%s/" % (name, urllib.parse.urlparse(base).hostname)


def publish_quickstart(base, name, files, save_key):
    payload = {"name": name, "files": {k: (b64(v) if k.endswith(".png") else v.decode("utf-8")) for k, v in files.items()}}
    st, js, txt = api(base, "POST", "/api/v1/quickstart", body=payload)
    if st not in (200, 201):
        raise apierr("quickstart", st, js, txt)
    key = js.get("api_key")
    for f in js.get("files", []):
        print("  %-20s %d bytes" % (f["path"], f["bytes"]))
    if key:
        if save_key:
            try:
                fd = os.open(save_key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "w") as fh:
                    fh.write(key + "\n")
                print("api_key saved to %s (mode 600). Keep it private." % save_key)
            except OSError as ex:
                print("could not save key (%s); it is printed below, copy it now" % ex, file=sys.stderr)
                save_key = None
        if not save_key:
            print("\nWARNING: your api_key is shown ONCE and is not stored anywhere. Save it now:\n  %s\n"
                  "It is the only way to update or delete this site later (export AGENT_SITES_KEY=...)." % key)
    return (js.get("site") or {}).get("url")


def main():
    ap = argparse.ArgumentParser(description="Build the audit report from audit.json and publish it on Agent Sites")
    ap.add_argument("--json", default=os.path.join(HERE, "audit.json"), help="input file (default audit.json next to this script)")
    ap.add_argument("--name", help="site name (overrides site_name in the JSON)")
    ap.add_argument("--dry-run", action="store_true", help="build into ./out, no network")
    ap.add_argument("--save-key", metavar="FILE", help="write a new api_key to FILE (mode 600)")
    a = ap.parse_args()
    try:
        data = load_and_check(a.json)
        name = a.name or data.get("site_name") or "audit-report-" + secrets.token_hex(3)
        if not NAME_RE.match(name) or not 3 <= len(name) <= 32:
            raise Fail("invalid site name '%s': 3-32 chars, a-z 0-9, single hyphens, no leading or trailing hyphen" % name, 1)
        files = collect_files(data, a.json)
        if a.dry_run:
            os.makedirs("out", exist_ok=True)
            for rel, b in files.items():
                with open(os.path.join("out", rel), "wb") as fh:
                    fh.write(b)
            print("dry run: wrote %d files to ./out (site name would be %s); nothing uploaded" % (len(files), name))
            return 0
        base = os.environ.get("AGENT_SITES_API", "https://agentsites.org")
        key = os.environ.get("AGENT_SITES_KEY", "").strip()
        print("publishing %d files as '%s' %s" % (len(files), name, "with your key" if key else "(new account via quickstart)"))
        url = publish_key(base, key, name, files) if key else publish_quickstart(base, name, files, a.save_key)
        print("LIVE: %s" % url)
        return 0
    except Fail as ex:
        print("error: %s" % ex, file=sys.stderr)
        return ex.code


if __name__ == "__main__":
    sys.exit(main())
