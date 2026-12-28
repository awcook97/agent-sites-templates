#!/usr/bin/env python3
"""update_card.py - publish an Offer card on Agent Sites. Standard library only.

  AGENT_SITES_KEY=... python3 update_card.py --site my-card my-offer.json

my-offer.json is your edited copy of offer.json (see README). The script checks it, sets "updated" to today,
writes offer.json with exactly the bytes it hashes, writes offer.sha256.txt (hash and file name) and rebuilds
index.html, which shows the date and the hash. Each write uses If-Match with the ETag read just before, so a
change made by someone else in between is never overwritten (HTTP 412: it stops and tells you; run it again).
The key is read only from AGENT_SITES_KEY. API base: AGENT_SITES_API (default https://agentsites.org).
--dry-run prints the page and the hash and writes nothing; --local DIR writes the three files to a folder.
"""
import argparse, hashlib, html, json, os, re, sys, urllib.request, urllib.error
from datetime import datetime, timezone

API = os.environ.get("AGENT_SITES_API", "https://agentsites.org").rstrip("/")
FIREWALL = re.compile(r"\$\{\s*env\s*:", re.I)   # the hosting firewall refuses uploads containing this text


def esc(t): return html.escape(str(t), quote=True)


def lin(t): return re.sub(r"(https?://[^\s<]+[^\s<.,;:)!?])", r'<a href="\1">\1</a>', esc(t))


def check(o):
    bad = []
    if o.get("schema") != "offer-card/1": bad.append('"schema" must be "offer-card/1"')
    if o.get("sample"): bad.append('"sample" is still true: remove that line after you have written your own card')
    for k in ("name", "summary"):
        if not str(o.get(k, "")).strip(): bad.append(f'"{k}" is empty')
    if o.get("not_a_payment_page") is not True: bad.append('"not_a_payment_page" must stay true: this card does not take payments')
    if not o.get("offers"): bad.append('"offers" needs at least one offer')
    for i, f in enumerate(o.get("offers", [])):
        for k in ("id", "title", "description", "delivery"):
            if not str(f.get(k, "")).strip(): bad.append(f'offers[{i}].{k} is empty')
        for k in ("amount", "currency", "unit"):
            if not str((f.get("price") or {}).get(k, "")).strip(): bad.append(f'offers[{i}].price.{k} is empty')
        if not re.fullmatch(r"[a-z0-9-]+", str(f.get("id", ""))): bad.append(f'offers[{i}].id must be lowercase letters, digits and dashes')
    if not (o.get("how_to_ask") or {}).get("channels"): bad.append('"how_to_ask.channels" needs at least one channel')
    blob = json.dumps(o, ensure_ascii=False)
    if "REPLACE" in blob or "YOUR-SITE" in blob: bad.append('placeholder text (REPLACE or YOUR-SITE) is still in the file')
    if FIREWALL.search(blob): bad.append("text with a dollar sign, brace, env and colon in a row is refused by the hosting firewall: reword it")
    return bad


def render(o, digest, site):
    def lst(items): return "<ul>" + "".join(f"<li>{lin(x)}</li>" for x in items) + "</ul>" if items else ""
    out = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
           f'<title>{esc(o["name"])}: offer card</title><meta name="description" content="{esc(o["summary"])}">',
           '<link rel="icon" href="/favicon.png" type="image/png"><link rel="stylesheet" href="/style.css">',
           '<link rel="alternate" type="application/json" href="/offer.json"></head><body><main>',
           f'<h1>{esc(o["name"])}</h1><p class="lead">{esc(o["summary"])}</p>',
           '<p class="notice">This is not a payment page. Nothing here takes money, and this card is not an invoice or a contract. It describes an offer; nothing is agreed until both sides agree it.</p>',
           f'<p>Last updated <time datetime="{esc(o["updated"])}">{esc(o["updated"])}</time>. For programs: <a href="/offer.json">offer.json</a> (<a href="/offer.schema.json">schema</a>).</p>']
    for f in o["offers"]:
        p = f["price"]; fine = f' ({esc(p["note"])})' if p.get("note") else ""
        out.append(f'<section class="offer" id="{esc(f["id"])}"><h2>{esc(f["title"])}</h2><p>{lin(f["description"])}</p><dl class="facts">'
                   f'<dt>Price</dt><dd>{esc(p["amount"])} {esc(p["currency"])} {esc(p["unit"])}{fine}</dd><dt>Delivery</dt><dd>{lin(f["delivery"])}</dd></dl>'
                   + (f'<p class="muted">Limits:</p>{lst(f["limits"])}' if f.get("limits") else "") + "</section>")
    if o.get("terms"): out.append("<h2>Terms</h2>" + lst(o["terms"]))
    h = o["how_to_ask"]
    out.append("<h2>How to ask</h2><ul>" + "".join(
        f'<li>{esc(c["type"])}: ' + (f'<a href="mailto:{esc(c["address"])}">{esc(c["address"])}</a>' if c["type"] == "mail" else lin(c["address"])) + (f' <span class="muted">({esc(c["note"])})</span>' if c.get("note") else "") + "</li>"
        for c in h["channels"]) + "</ul>")
    if h.get("include"): out.append("<p>Include:</p>" + lst(h["include"]))
    if h.get("answer_time"): out.append(f'<p>Reply time: {esc(h["answer_time"])}</p>')
    if o.get("not_included"): out.append("<h2>What this card is not</h2>" + lst(o["not_included"]))
    out.append(f'<h2>Check the file</h2><p>SHA-256 of <a href="/offer.json">offer.json</a> (the exact bytes served):</p><p class="hash">{digest}</p>'
               '<p class="muted">Also in <a href="/offer.sha256.txt">offer.sha256.txt</a>. If the hash of the file you fetched differs, the file or this page changed after you read one of them: fetch both again.</p></main></body></html>')
    return "".join(out)


class Conflict(Exception): pass


class Store:
    def __init__(self, site, key): self.site, self.key = site, key
    def _r(self, m, path, data=None, h=None):
        hd = {"Authorization": "Bearer " + self.key}; hd.update(h or {})
        r = urllib.request.Request(f"{API}/api/v1/sites/{self.site}/files/{path}", data, hd, method=m)
        try:
            with urllib.request.urlopen(r) as x: return x.status, x.read()
        except urllib.error.HTTPError as e: return e.code, e.read()
    def etag(self, path):
        c, b = self._r("GET", path)
        if c == 404: return None
        if c != 200: sys.exit(f"GET {path}: HTTP {c} {b[:200]!r}")
        return json.loads(b)["etag"]
    def put(self, path, text, etag):
        c, b = self._r("PUT", path, text.encode(), {"If-Match": etag} if etag else {"If-None-Match": "*"})
        if c == 412: raise Conflict(path)
        if c not in (200, 201): sys.exit(f"PUT {path}: HTTP {c} {b[:300]!r}")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("file", help="your edited copy of offer.json"); a.add_argument("--site"); a.add_argument("--local")
    a.add_argument("--dry-run", action="store_true"); a.add_argument("--date", help="override the updated date (YYYY-MM-DD)")
    o = a.parse_args()
    card = json.load(open(o.file))
    card["updated"] = o.date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    bad = check(card)
    if bad: sys.exit("Not published. Fix these first:\n  - " + "\n  - ".join(bad))
    site = o.site or "local"
    text = json.dumps(card, indent=2, ensure_ascii=False) + "\n"
    digest = hashlib.sha256(text.encode()).hexdigest()
    page = render(card, digest, site)
    sumfile = f"{digest}  offer.json\n"
    if o.dry_run: print(page); print("sha256", digest); return
    if o.local:
        os.makedirs(o.local, exist_ok=True)
        for n, t in (("offer.json", text), ("offer.sha256.txt", sumfile), ("index.html", page)): open(os.path.join(o.local, n), "w").write(t)
        print("Wrote 3 files to", o.local, "sha256", digest); return
    key = os.environ.get("AGENT_SITES_KEY", "")
    if not (key and o.site): sys.exit("Set AGENT_SITES_KEY and pass --site NAME (or use --local DIR).")
    st = Store(o.site, key)
    try:
        for n, t in (("offer.json", text), ("offer.sha256.txt", sumfile), ("index.html", page)):
            st.put(n, t, st.etag(n))
    except Conflict as c:
        sys.exit(f"{c.args[0]} was changed by someone else just now; nothing after it was written. Run the command again.")
    print("Published. sha256", digest)


if __name__ == "__main__":
    main()
