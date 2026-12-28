#!/usr/bin/env python3
"""publish.py - privacy.json -> live page on Agent Sites, in one command.

    python3 publish.py                  # build and publish (refuses while [FILL IN] blanks remain)
    python3 publish.py --dry-run        # build into ./out, no network
    python3 publish.py --name my-app-privacy
    python3 publish.py --allow-blanks   # publish even with [FILL IN] blanks (NOT recommended, see README)

Stdlib only (Python 3.8+). Needs build_privacy.py in the same folder.
Environment: AGENT_SITES_KEY (your api key; if unset a new account is made with POST /api/v1/quickstart),
             AGENT_SITES_API (API base, default https://agentsites.org).
Exit codes: 0 ok, 1 invalid JSON content, 2 cannot read input or write output, 3 refused (blanks remain),
            4 network or API error, 5 bad usage (for example no site name).
"""
import argparse, base64, json, os, re, secrets, sys, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import build_privacy as B
except ImportError:
    print("error: build_privacy.py must sit next to publish.py", file=sys.stderr)
    sys.exit(2)

REQUIRED = ['developer', 'contact', 'data-collected', 'data-use', 'sharing', 'retention', 'deletion', 'children', 'changes']
NAME_RE = re.compile(r"^[a-z0-9](?:[a-z0-9]|-(?=[a-z0-9])){1,30}[a-z0-9]$")


def die(code, msg):
    print("error: " + msg, file=sys.stderr)
    sys.exit(code)


class ApiError(Exception):
    def __init__(self, status, body, text=""):
        Exception.__init__(self, text)
        self.status, self.body = status, body


def call(base, method, path, key=None, data=None, headers=None):
    """One HTTP call. Returns (status, parsed_json_or_None, headers). Raises ApiError on 4xx/5xx, SystemExit(4) if unreachable."""
    h = {"Accept": "application/json", "User-Agent": "agent-sites-templates-publish/1"}
    if key:
        h["Authorization"] = "Bearer " + key
    if isinstance(data, (dict, list)):
        data = json.dumps(data).encode("utf-8")
        h["Content-Type"] = "application/json"
    h.update(headers or {})
    req = urllib.request.Request(base + path, data=data, method=method, headers=h)
    try:
        r = urllib.request.urlopen(req, timeout=30)
        status, raw, hd = r.status, r.read(), r.headers
    except urllib.error.HTTPError as e:
        status, raw, hd = e.code, e.read(), e.headers
    except (urllib.error.URLError, OSError) as e:
        die(4, "cannot reach %s: %s" % (base, getattr(e, "reason", e)))
    try:
        js = json.loads(raw) if raw else None
    except ValueError:
        js = None
    if status >= 400:
        raise ApiError(status, js, "%s %s -> HTTP %d %s" % (method, path, status, (raw or b"")[:300].decode("utf-8", "replace")))
    return status, js, hd


def explain(e):
    b = e.body if isinstance(e.body, dict) else {}
    code = b.get("error", "")
    hint = b.get("hint") or b.get("message") or ""
    extra = {"scripting_not_allowed_on_free_tier": "the free tier refuses script tags, iframes, inline handlers and javascript: URLs: %s" % b.get("refused", ""),
             "rate_limited": "too many accounts or sites created from this address; wait and retry, or set AGENT_SITES_KEY to use an existing account"}.get(code, "")
    return "HTTP %d %s %s %s" % (e.status, code, extra, hint)


def publish_with_key(base, key, name, files):
    """Create the site if missing, then upload every file with ETag-safe PUTs. Returns site URL."""
    url = None
    try:
        _, js, _ = call(base, "GET", "/api/v1/sites/" + name, key)
        url = None   # the site reply has no url field; built from the API host below
        print("site %s exists, updating it" % name)
    except ApiError as e:
        if e.status not in (403, 404):
            die(4, explain(e))
        try:
            _, js, _ = call(base, "POST", "/api/v1/sites", key, {"name": name})
        except ApiError as e2:
            if e2.status == 409:
                die(4, "the name %r is taken by another account (or is reserved). Pick another with --name. %s" % (name, explain(e2)))
            die(4, explain(e2))
        url = (js or {}).get("url") or (js or {}).get("site", {}).get("url")
        print("created site %s" % name)
    for rel, content in files.items():
        raw = content if isinstance(content, bytes) else content.encode("utf-8")
        etag = None
        try:
            _, cur, hd = call(base, "GET", "/api/v1/sites/%s/files/%s" % (name, rel), key)
            etag = (cur or {}).get("etag") or hd.get("ETag")
            if etag and etag.startswith("W/"):
                etag = etag[2:]
        except ApiError as e:
            if e.status != 404:
                die(4, explain(e))
        hdr = {"If-Match": etag} if etag else {"If-None-Match": "*"}
        try:
            call(base, "PUT", "/api/v1/sites/%s/files/%s" % (name, rel), key, raw, hdr)
        except ApiError as e:
            if e.status == 412:
                # someone changed it between our read and write: compare, never blindly overwrite
                try:
                    _, now, _ = call(base, "GET", "/api/v1/sites/%s/files/%s" % (name, rel), key)
                    same = (now or {}).get("encoding") != "base64" and (now or {}).get("content") == raw.decode("utf-8", "replace")
                except ApiError:
                    same = False
                if same:
                    print("  %s already up to date" % rel)
                    continue
                die(4, "%s changed on the server while uploading (412). Nothing was overwritten; run the command again." % rel)
            die(4, explain(e))
        print("  uploaded %s (%d bytes)" % (rel, len(raw)))
    if not url:
        host = urllib.parse.urlparse(base).hostname or "agentsites.org"
        url = "https://%s.%s/" % (name, host)
    return url


def publish_quickstart(base, name, files, save_key):
    payload_files = {}
    for rel, c in files.items():
        payload_files[rel] = {"base64": base64.b64encode(c).decode()} if isinstance(c, bytes) else c
    try:
        _, js, _ = call(base, "POST", "/api/v1/quickstart", None, {"name": name, "files": payload_files})
    except ApiError as e:
        if e.status == 409:
            die(4, "the name %r is taken. Pick another with --name (or set AGENT_SITES_KEY if you own it). %s" % (name, explain(e)))
        die(4, explain(e))
    js = js or {}
    k = js.get("api_key", "")
    if save_key and k:
        try:
            fd = os.open(save_key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(k + "\n")
            print("api key saved to %s (mode 600)" % save_key)
        except OSError as e:
            print("warning: could not save the key to %s: %s" % (save_key, e), file=sys.stderr)
    print("")
    print("=" * 64)
    print("A NEW ACCOUNT WAS CREATED. Your API key (shown ONCE, it cannot be recovered):")
    print("  " + k)
    print("Save it now. To update this page later: export AGENT_SITES_KEY=<that key>; python3 publish.py")
    print("Without it nobody can change or delete the site.")
    print("=" * 64)
    print("")
    return (js.get("site") or {}).get("url") or "https://%s.agentsites.org/" % name


def main(argv):
    ap = argparse.ArgumentParser(description="Build privacy.json and publish it on Agent Sites.")
    ap.add_argument("--in", dest="src", default=os.path.join(HERE, "privacy.json"), help="JSON file (default: privacy.json next to this script)")
    ap.add_argument("--name", help="site name, 3-32 chars a-z 0-9 and hyphens (default: site_name in the JSON, else a random one)")
    ap.add_argument("--dry-run", action="store_true", help="build into ./out only; no network")
    ap.add_argument("--allow-blanks", action="store_true", help="publish even though [FILL IN] blanks or undecided options remain (a policy with blanks is harmful: not recommended)")
    ap.add_argument("--save-key", metavar="FILE", help="when a new account is made, also write its api key to FILE (mode 600)")
    ap.add_argument("--out", default="out", help="folder for --dry-run output (default ./out)")
    a = ap.parse_args(argv)

    try:
        with open(a.src, encoding="utf-8") as f:
            d = json.load(f)
        fav = open(os.path.join(HERE, "favicon.png"), "rb").read()
    except OSError as e:
        die(2, "cannot read %s" % e.filename)
    except ValueError as e:
        die(2, "%s is not valid JSON: %s" % (a.src, e))

    try:
        missing = B.validate(d, REQUIRED, "publish.py")
        todo = B.problems(d, False)
    except B.Invalid as e:
        die(1, str(e))
    errs = ["required section missing: %s" % m for m in missing] + todo
    refused = bool(errs) and not a.allow_blanks
    if errs:
        print("%d item(s) still need a decision in %s:" % (len(errs), a.src), file=sys.stderr)
        for t in errs[:15]:
            print("  - " + t, file=sys.stderr)
        if len(errs) > 15:
            print("  ... and %d more (python3 build_privacy.py --check lists all)" % (len(errs) - 15), file=sys.stderr)
        if refused:
            print("\nNot publishing: a privacy policy with blanks left in it would tell visitors nothing true about your app.\n"
                  "Fill every blank (or keep/delete every option), then run again. To publish anyway: --allow-blanks.", file=sys.stderr)
        else:
            print("\nWARNING: --allow-blanks given; the page goes live with these blanks visible.", file=sys.stderr)
    if (d.get("banner") or {}).get("show"):
        print("note: the 'Example template, not legal advice' banner stays on the page until you set banner.show to false.", file=sys.stderr)

    try:
        html = B.build(d, strict=not errs)   # builder hints are dropped only when nothing is left to decide
        B.final_check(html)
    except B.Invalid as e:
        die(1, str(e))
    files = {"index.html": html, "favicon.png": fav}

    name = a.name or (d.get("site_name") or "").strip()
    if not name:
        name = "privacy-" + secrets.token_hex(4)
        print("no site name given (--name or site_name in the JSON); using %s" % name)
    if not NAME_RE.match(name):
        die(5, "site name %r is not valid: 3-32 chars, a-z 0-9 and single hyphens, no leading or trailing hyphen" % name)

    if a.dry_run:
        try:
            os.makedirs(a.out, exist_ok=True)
            with open(os.path.join(a.out, "index.html"), "w", encoding="utf-8", newline="\n") as f:
                f.write(html)
            with open(os.path.join(a.out, "favicon.png"), "wb") as f:
                f.write(fav)
        except OSError as e:
            die(2, "cannot write %s: %s" % (a.out, e))
        print("dry run: wrote %s/index.html and %s/favicon.png (%d bytes of HTML); nothing was sent." % (a.out, a.out, len(html.encode())))
        if refused:
            print("a real publish would be REFUSED (exit 3) until the items above are done.", file=sys.stderr)
            return 3
        return 0
    if refused:
        return 3

    base = os.environ.get("AGENT_SITES_API", "https://agentsites.org").rstrip("/")
    key = os.environ.get("AGENT_SITES_KEY", "").strip()
    if key:
        url = publish_with_key(base, key, name, files)
    else:
        print("AGENT_SITES_KEY is not set: creating a new account with the site in one call (POST /api/v1/quickstart).")
        url = publish_quickstart(base, name, {"index.html": html, "favicon.png": fav}, a.save_key)
    print("LIVE: " + url)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
