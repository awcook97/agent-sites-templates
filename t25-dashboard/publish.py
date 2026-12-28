#!/usr/bin/env python3
"""publish.py - build the dashboard from dashboard.json and publish it on Agent Sites (https://agentsites.org).

Standard library only (Python 3.8+). One command:   python3 publish.py

  python3 publish.py                    # build + publish; prints the live URL
  python3 publish.py --dry-run          # build into ./out, no network
  python3 publish.py --name my-site     # site name (else JSON "site_name", else a random one)
  python3 publish.py --save-key FILE    # with no AGENT_SITES_KEY: also write the new API key to FILE (mode 600)

With env AGENT_SITES_KEY set: creates the site if it is missing, then uploads with ETag-safe PUTs
(If-Match on files that already exist, so a change made by someone else is never overwritten).
Without a key: one call to POST /api/v1/quickstart creates an account, the site and the files.
The api_key is printed ONCE: save it. Nothing is written to disk unless you pass --save-key.
API base: env AGENT_SITES_API (default https://agentsites.org).
Exit codes: 0 ok, 1 invalid input, 2 file/usage error, 3 network/API error (incl. a refused key).
"""
import argparse, base64, html, json, math, os, re, sys
import urllib.error, urllib.request

LIMITS = dict(kpis=8, series=4, points=60, categories=30, columns=12, rows=200)
E = lambda s: html.escape(str(s), quote=True)


# ---------------------------------------------------------------- validation
def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def validate(d):
    errs = []
    def err(path, msg): errs.append("%s: %s" % (path, msg))
    def s(obj, key, path, req=False, maxlen=300):
        v = obj.get(key)
        if v is None:
            if req: err(path + "." + key, "required")
            return
        if not isinstance(v, str): return err(path + "." + key, "must be a string")
        if req and not v.strip(): err(path + "." + key, "must not be empty")
        if len(v) > maxlen: err(path + "." + key, "longer than %d characters" % maxlen)
    def known(obj, allowed, path):
        for k in obj:
            if k not in allowed: err(path + "." + k, "unknown field (allowed: %s)" % ", ".join(sorted(allowed)))
    def url(obj, key, path):
        v = obj.get(key)
        if v is not None and not (isinstance(v, str) and re.match(r"^https?://[^\s<>\"']+$", v)):
            err(path + "." + key, "must be an http(s) URL")

    if not isinstance(d, dict): return ["top level must be a JSON object"]
    known(d, {"title", "subtitle", "description", "updated", "lang", "site_url", "sample", "note", "note_url",
              "footer", "site_name", "kpis", "line_chart", "bar_chart", "table", "$schema"}, "$")
    s(d, "title", "$", True, 120)
    for k in ("subtitle", "description", "note", "footer"): s(d, k, "$")
    if d.get("updated") is not None and not (isinstance(d["updated"], str) and re.match(r"^\d{4}-\d{2}-\d{2}$", d["updated"])):
        err("$.updated", "must be YYYY-MM-DD")
    if d.get("lang") is not None and not (isinstance(d["lang"], str) and re.match(r"^[a-z]{2,3}(-[A-Za-z0-9]+)?$", d["lang"])):
        err("$.lang", "must be a language tag such as en or pt-BR")
    if "sample" in d and not isinstance(d["sample"], bool): err("$.sample", "must be true or false")
    url(d, "site_url", "$"); url(d, "note_url", "$")

    kp = d.get("kpis", [])
    if not isinstance(kp, list): err("$.kpis", "must be an array")
    else:
        if len(kp) > LIMITS["kpis"]: err("$.kpis", "at most %d tiles" % LIMITS["kpis"])
        for i, k in enumerate(kp):
            p = "$.kpis[%d]" % i
            if not isinstance(k, dict): err(p, "must be an object"); continue
            known(k, {"label", "value", "unit", "delta", "trend", "good", "delta_label", "spark"}, p)
            s(k, "label", p, True, 60); s(k, "unit", p, False, 12); s(k, "delta", p, False, 24); s(k, "delta_label", p, False, 40)
            v = k.get("value")
            if isinstance(v, bool) or not isinstance(v, (str, int, float)) or (_num(v) is False and not isinstance(v, str)):
                err(p + ".value", "required: a string or a finite number")
            if k.get("trend") not in (None, "up", "down", "flat"): err(p + ".trend", 'must be "up", "down" or "flat"')
            if "good" in k and not isinstance(k["good"], bool): err(p + ".good", "must be true or false")
            sp = k.get("spark")
            if sp is not None:
                if not (isinstance(sp, list) and 2 <= len(sp) <= LIMITS["points"] and all(_num(x) for x in sp)):
                    err(p + ".spark", "must be 2..%d finite numbers" % LIMITS["points"])

    def series_check(ch, p, n, key, nullable):
        ss = ch.get("series")
        if not isinstance(ss, list) or not ss: return err(p + ".series", "required: a non-empty array")
        if len(ss) > LIMITS["series"]: err(p + ".series", "at most %d series (palette and patterns)" % LIMITS["series"])
        names = []
        for j, se in enumerate(ss):
            q = "%s.series[%d]" % (p, j)
            if not isinstance(se, dict): err(q, "must be an object"); continue
            known(se, {"name", "values"}, q); s(se, "name", q, True, 30)
            names.append(se.get("name"))
            vals = se.get("values")
            if not isinstance(vals, list): err(q + ".values", "required: an array"); continue
            if len(vals) != n: err(q + ".values", "has %d values but %s has %d" % (len(vals), key, n))
            for m, x in enumerate(vals):
                if x is None and nullable: continue
                if not _num(x): err("%s.values[%d]" % (q, m), "must be a finite number%s" % (" or null" if nullable else ""))
                elif not nullable and x < 0: err("%s.values[%d]" % (q, m), "bars cannot be negative")
            if nullable and all(x is None for x in vals if True) and vals: err(q + ".values", "all null")
        if len(set(names)) != len(names): err(p + ".series", "series names must be unique")

    for key, labels in (("line_chart", "x"), ("bar_chart", "categories")):
        ch = d.get(key)
        if ch is None: continue
        p = "$." + key
        if not isinstance(ch, dict): err(p, "must be an object"); continue
        known(ch, {"title", "description", "x_label", "y_label", labels, "series"}, p)
        for k in ("title", "description", "x_label", "y_label"): s(ch, k, p, k == "title", 300)
        lab = ch.get(labels)
        mx, mn = (LIMITS["points"], 2) if key == "line_chart" else (LIMITS["categories"], 1)
        if not (isinstance(lab, list) and mn <= len(lab) <= mx and all(isinstance(x, str) for x in lab)):
            err("%s.%s" % (p, labels), "must be %d..%d strings" % (mn, mx)); continue
        series_check(ch, p, len(lab), labels, key == "line_chart")

    t = d.get("table")
    if t is not None:
        p = "$.table"
        if not isinstance(t, dict): err(p, "must be an object")
        else:
            known(t, {"title", "caption", "columns", "rows"}, p); s(t, "title", p, True); s(t, "caption", p)
            cols = t.get("columns"); rows = t.get("rows")
            if not (isinstance(cols, list) and 1 <= len(cols) <= LIMITS["columns"]): err(p + ".columns", "must be 1..%d columns" % LIMITS["columns"]); cols = []
            keys = []
            for i, c in enumerate(cols):
                q = "%s.columns[%d]" % (p, i)
                if not isinstance(c, dict): err(q, "must be an object"); continue
                known(c, {"key", "label", "align"}, q); s(c, "key", q, True, 60); s(c, "label", q, True, 60)
                if c.get("align") not in (None, "left", "right", "center"): err(q + ".align", "left, right or center")
                keys.append(c.get("key"))
            if not isinstance(rows, list) or len(rows) > LIMITS["rows"]: err(p + ".rows", "must be an array of at most %d rows" % LIMITS["rows"])
            else:
                for i, r in enumerate(rows):
                    if not isinstance(r, dict): err("%s.rows[%d]" % (p, i), "must be an object"); continue
                    for k, v in r.items():
                        if k not in keys: err("%s.rows[%d].%s" % (p, i, k), "no column with this key")
                        elif v is not None and (isinstance(v, (dict, list)) or (isinstance(v, float) and not math.isfinite(v))):
                            err("%s.rows[%d].%s" % (p, i, k), "must be text, number, boolean or null")
    return errs


# ---------------------------------------------------------------- numbers / scales
def fmt(v, step=None):
    if isinstance(v, str): return v
    if step is not None and step < 1:
        dec = max(0, -int(math.floor(math.log10(step))))
        return "{:,.{}f}".format(v, dec)
    if float(v).is_integer(): return "{:,}".format(int(v))
    return "{:,.2f}".format(v).rstrip("0").rstrip(".")


def nice_scale(lo, hi, target=5):
    """Return (ticks, lo, hi, step) with 'nice' round numbers covering [lo, hi]."""
    if hi == lo:
        hi = lo + 1 if lo >= 0 else lo; lo = lo if lo >= 0 else lo - 1
    raw = (hi - lo) / max(target, 1)
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    a = math.floor(lo / step + 1e-9) * step
    b = math.ceil(hi / step - 1e-9) * step
    n = int(round((b - a) / step))
    return [round(a + i * step, 10) for i in range(n + 1)], a, b, step


def trunc(s, n):
    return s if len(s) <= n else s[: n - 1] + "\u2026"


# ---------------------------------------------------------------- SVG pieces
DASH = ["", "7 3", "2 3", "8 3 2 3"]


def marker(i, x, y, r=3.6):
    c = 'class="m s%d"' % i
    if i == 0: return '<circle %s cx="%.1f" cy="%.1f" r="%.1f"/>' % (c, x, y, r)
    if i == 1: return '<rect %s x="%.1f" y="%.1f" width="%.1f" height="%.1f"/>' % (c, x - r, y - r, 2 * r, 2 * r)
    if i == 2: return '<path %s d="M%.1f %.1fL%.1f %.1fL%.1f %.1fZ"/>' % (c, x, y - r - 1, x + r + 1, y + r, x - r - 1, y + r)
    return '<path %s d="M%.1f %.1fL%.1f %.1fL%.1f %.1fL%.1f %.1fZ"/>' % (c, x, y - r - 1.5, x + r + 1.5, y, x, y + r + 1.5, x - r - 1.5, y)


def patterns(pid):
    # series 0 solid, 1 diagonal stripes, 2 dots, 3 cross-hatch; all outlined in the series colour
    out = ["<defs>"]
    out.append('<pattern id="%s-p1" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" class="pbg"/><rect width="2.6" height="6" class="pf s1"/></pattern>' % pid)
    out.append('<pattern id="%s-p2" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" class="pbg"/><circle cx="3" cy="3" r="1.6" class="pf s2"/></pattern>' % pid)
    out.append('<pattern id="%s-p3" width="6" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" class="pbg"/><rect width="6" height="1.6" y="2.2" class="pf s3"/><rect width="1.6" height="6" x="2.2" class="pf s3"/></pattern>' % pid)
    out.append("</defs>")
    return "".join(out)


def legend(names, kind):
    items = []
    for i, n in enumerate(names):
        if kind == "line":
            sw = '<svg class="sw" viewBox="0 0 30 12" width="30" height="12" aria-hidden="true" focusable="false"><line x1="1" y1="6" x2="29" y2="6" class="ln s%d"%s/>%s</svg>' % (
                i, ' stroke-dasharray="%s"' % DASH[i] if DASH[i] else "", marker(i, 15, 6, 3))
        else:
            fill = "fill:url(#%%PID%%-p%d)" % i if i else ""
            sw = '<svg class="sw" viewBox="0 0 20 12" width="20" height="12" aria-hidden="true" focusable="false"><rect x="1" y="1" width="18" height="10" class="bar s%d"%s/></svg>' % (
                i, ' style="%s"' % fill if fill else "")
        items.append("<li>%s<span>%s</span></li>" % (sw, E(n)))
    return '<ul class="legend" aria-label="Legend">%s</ul>' % "".join(items)


def describe_series(names, vals, labels):
    out = []
    for n, v in zip(names, vals):
        pts = [(x, l) for x, l in zip(v, labels) if x is not None]
        if not pts: continue
        hi = max(pts, key=lambda t: t[0]); lo = min(pts, key=lambda t: t[0])
        out.append("%s: first %s (%s), last %s (%s), highest %s (%s), lowest %s (%s)." % (
            n, fmt(pts[0][0]), pts[0][1], fmt(pts[-1][0]), pts[-1][1], fmt(hi[0]), hi[1], fmt(lo[0]), lo[1]))
    return " ".join(out)


def line_chart(ch, pid):
    W, H = 420, 270
    L, R, T, B = 44, 40, 12, 48
    xs, ser = ch["x"], ch["series"]
    allv = [v for s in ser for v in s["values"] if v is not None]
    lo, hi = min(allv), max(allv)
    base = 0 if lo >= 0 and lo <= 0.6 * hi else lo
    ticks, a, b, step = nice_scale(min(base, lo), hi)
    pw, ph = W - L - R, H - T - B
    n = len(xs)
    X = lambda i: L + (pw * i / (n - 1))
    Y = lambda v: T + ph * (1 - (v - a) / (b - a))
    o = []
    for t in ticks:
        y = Y(t)
        o.append('<line class="grid" x1="%d" x2="%d" y1="%.1f" y2="%.1f"/><text class="tick" x="%d" y="%.1f" text-anchor="end" dominant-baseline="middle">%s</text>' % (L, W - R, y, y, L - 6, y, E(fmt(t, step))))
    maxlen = max(len(x) for x in xs)
    every = max(1, int(math.ceil(n * (maxlen * 6.8 + 10) / pw)))
    for i, x in enumerate(xs):
        if i % every == 0 or i == n - 1 and (n - 1) % every == 0:
            o.append('<line class="axis" x1="%.1f" x2="%.1f" y1="%d" y2="%d"/><text class="tick" x="%.1f" y="%d" text-anchor="middle">%s</text>' % (X(i), X(i), T + ph, T + ph + 4, X(i), T + ph + 17, E(x)))
    o.append('<line class="axis" x1="%d" x2="%d" y1="%d" y2="%d"/>' % (L, W - R, T + ph, T + ph))
    if ch.get("x_label"): o.append('<text class="axl" x="%.1f" y="%d" text-anchor="middle">%s</text>' % (L + pw / 2, H - 6, E(ch["x_label"])))
    ends = []
    for i, s in enumerate(ser):
        segs, cur = [], []
        for k, v in enumerate(s["values"]):
            if v is None:
                if cur: segs.append(cur); cur = []
            else: cur.append((X(k), Y(v)))
        if cur: segs.append(cur)
        da = ' stroke-dasharray="%s"' % DASH[i] if DASH[i] else ""
        for sg in segs:
            if len(sg) > 1: o.append('<polyline class="ln s%d"%s points="%s"/>' % (i, da, " ".join("%.1f,%.1f" % p for p in sg)))
        for sg in segs:
            for (x, y) in sg: o.append(marker(i, x, y, 3.2 if n > 20 and False else 3.4))
        lastk = max(k for k, v in enumerate(s["values"]) if v is not None)
        ends.append([Y(s["values"][lastk]), i, s["values"][lastk]])
    # direct value labels at the line ends, nudged apart
    ends.sort(); prev = -99
    for e in ends:
        e[0] = max(e[0], prev + 13); prev = e[0]
    for y, i, v in ends:
        o.append('<text class="endl s%d" x="%d" y="%.1f" dominant-baseline="middle">%s</text>' % (i, W - R + 6, y, E(fmt(v, step))))
    return W, H, "".join(o), [s["name"] for s in ser]


def bar_chart(ch, pid):
    cats, ser = ch["categories"], ch["series"]
    W = 420
    L = min(150, max(60, int(max(len(trunc(c, 22)) for c in cats) * 6.6 + 10)))
    R, T, B = 36, 8, 46
    bh, gap, ggap = 13, 3, 12
    ns = len(ser)
    gh = ns * bh + (ns - 1) * gap
    ph = len(cats) * gh + (len(cats) + 1) * ggap
    H = T + ph + B
    pw = W - L - R
    hi = max(v for s in ser for v in s["values"])
    ticks, a, b, step = nice_scale(0, hi if hi > 0 else 1)
    X = lambda v: L + pw * v / b
    o = [patterns(pid)]
    for t in ticks:
        x = X(t)
        o.append('<line class="grid" x1="%.1f" x2="%.1f" y1="%d" y2="%d"/><text class="tick" x="%.1f" y="%d" text-anchor="middle">%s</text>' % (x, x, T, T + ph, x, T + ph + 15, E(fmt(t, step))))
    for ci, c in enumerate(cats):
        y0 = T + ggap + ci * (gh + ggap)
        o.append('<text class="tick" x="%d" y="%.1f" text-anchor="end" dominant-baseline="middle">%s%s</text>' % (L - 6, y0 + gh / 2, "<title>%s</title>" % E(c) if len(c) > 22 else "", E(trunc(c, 22))))
        for si, s in enumerate(ser):
            v = s["values"][ci]; y = y0 + si * (bh + gap); w = max(pw * v / b, 0)
            style = ' style="fill:url(#%s-p%d)"' % (pid, si) if si else ""
            o.append('<rect class="bar s%d" x="%d" y="%.1f" width="%.1f" height="%d"%s/>' % (si, L, y, w, bh, style))
            o.append('<text class="val" x="%.1f" y="%.1f" dominant-baseline="middle">%s</text>' % (L + w + 4, y + bh / 2, E(fmt(v, step))))
    o.append('<line class="axis" x1="%d" x2="%d" y1="%d" y2="%d"/>' % (L, L, T, T + ph))
    if ch.get("y_label"): o.append('<text class="axl" x="%.1f" y="%d" text-anchor="middle">%s</text>' % (L + pw / 2, H - 6, E(ch["y_label"])))
    return W, H, "".join(o), [s["name"] for s in ser]


def figure(kind, ch, pid):
    W, H, body, names = (line_chart if kind == "line" else bar_chart)(ch, pid)
    labels = ch["x"] if kind == "line" else ch["categories"]
    vals = [s["values"] for s in ch["series"]]
    desc = (ch.get("description", "") + " " if ch.get("description") else "") + (
        "%s chart with %d series. " % ("Line" if kind == "line" else "Horizontal bar", len(names)) + describe_series(names, vals, labels))
    svg = ('<svg class="chart" viewBox="0 0 %d %d" role="img" aria-labelledby="%s-t %s-d" xmlns="http://www.w3.org/2000/svg">'
           '<title id="%s-t">%s</title><desc id="%s-d">%s</desc>%s</svg>') % (W, H, pid, pid, pid, E(ch["title"]), pid, E(desc.strip()), body)
    leg = legend(names, kind).replace("%PID%", pid) if len(names) > 1 or kind == "line" else ""
    # data table (also the accessible and no-image fallback)
    th = "".join('<th scope="col" class="num">%s</th>' % E(n) for n in names)
    rows = "".join("<tr><th scope=\"row\">%s</th>%s</tr>" % (E(l), "".join('<td class="num">%s</td>' % ("" if v[i] is None else E(fmt(v[i]))) for v in vals)) for i, l in enumerate(labels))
    tbl = '<details class="data"><summary>Show the numbers for this chart</summary><div class="tw"><table><caption class="sr">%s</caption><thead><tr><th scope="col">%s</th>%s</tr></thead><tbody>%s</tbody></table></div></details>' % (
        E(ch["title"]), E(ch.get("x_label") or ch.get("y_label") or ""), th, rows)
    sub = '<p class="cap">%s</p>' % E(ch["description"]) if ch.get("description") else ""
    ylab = '<p class="ylab">%s</p>' % E(ch["y_label"]) if kind == "line" and ch.get("y_label") else ""
    return '<figure class="card"><figcaption><h3>%s</h3>%s</figcaption>%s%s%s%s</figure>' % (E(ch["title"]), sub, leg, ylab, svg, tbl)


def spark(vals, i):
    W, H = 80, 26
    lo, hi = min(vals), max(vals)
    rng = (hi - lo) or 1
    pts = ["%.1f,%.1f" % (2 + (W - 4) * k / (len(vals) - 1), 3 + (H - 6) * (1 - (v - lo) / rng)) for k, v in enumerate(vals)]
    x, y = pts[-1].split(",")
    return '<svg class="spark" viewBox="0 0 %d %d" width="%d" height="%d" aria-hidden="true" focusable="false"><polyline class="ln s0" points="%s"/><circle class="m s0" cx="%s" cy="%s" r="2.6"/></svg>' % (W, H, W, H, " ".join(pts), x, y)


def kpi(k, i):
    arrow = {"up": "\u25B2", "down": "\u25BC", "flat": "\u25AC"}.get(k.get("trend"), "")
    good = k.get("good")
    verdict = "" if good is None or k.get("trend") == "flat" else (" Better" if good else " Worse")
    delta = ""
    if k.get("delta"):
        cls = "up" if k.get("trend") == "up" else "down" if k.get("trend") == "down" else "flat"
        delta = '<p class="delta %s %s"><span aria-hidden="true">%s</span> %s%s%s</p>' % (
            cls, "good" if good else "bad" if good is False else "", arrow, E(k["delta"]), (" <span class=\"vd\">(%s)</span>" % E(verdict.strip())) if verdict else "",
            (" <span class=\"dl\">%s</span>" % E(k["delta_label"])) if k.get("delta_label") else "")
    unit = '<span class="unit">%s</span>' % E(k["unit"]) if k.get("unit") else ""
    sp = spark(k["spark"], i) if k.get("spark") else ""
    return '<li class="kpi"><p class="kl">%s</p><p class="kv">%s%s</p>%s%s</li>' % (E(k["label"]), E(fmt(k["value"])), unit, delta, sp)


def table(t):
    cols = t["columns"]
    al = lambda c: ' class="%s"' % c["align"] if c.get("align") in ("right", "center") else ""
    head = "".join('<th scope="col"%s>%s</th>' % (al(c), E(c["label"])) for c in cols)
    body = []
    for r in t["rows"]:
        cells = []
        for j, c in enumerate(cols):
            v = r.get(c["key"]); txt = "" if v is None else (fmt(v) if _num(v) else str(v))
            cells.append(("<th scope=\"row\"%s>%s</th>" if j == 0 else "<td%s>%s</td>") % (al(c), E(txt)))
        body.append("<tr>%s</tr>" % "".join(cells))
    cap = '<caption>%s</caption>' % E(t.get("caption") or t["title"])
    return '<section class="card" aria-labelledby="tbl-h"><h2 id="tbl-h">%s</h2><div class="tw" tabindex="0" role="region" aria-labelledby="tbl-h"><table>%s<thead><tr>%s</tr></thead><tbody>%s</tbody></table></div></section>' % (
        E(t["title"]), cap, head, "".join(body))


CSS = """
:root{color-scheme:light dark;--bg:#fff;--surface:#f5f7fa;--text:#15181e;--muted:#515a6a;--border:#d5dae3;--grid:#e3e7ee;--accent:#0b5cad;
--c0:#0072B2;--c1:#D55E00;--c2:#007a5a;--c3:#B0508A;--good:#006b3c;--bad:#a8321a;--max:68rem;
--font:system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
@media (prefers-color-scheme:dark){:root{--bg:#12151b;--surface:#1b1f28;--text:#e8ebf2;--muted:#a6aebd;--border:#313746;--grid:#2a303d;--accent:#7fb6f0;
--c0:#56B4E9;--c1:#F0A04B;--c2:#4fd1a5;--c3:#E79AC8;--good:#5fd39a;--bad:#ff8f7a}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:1rem/1.55 var(--font)}
a{color:var(--accent)}a:focus-visible,summary:focus-visible,.tw:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.skip{position:absolute;left:-999px;top:0;background:var(--accent);color:var(--bg);padding:.5rem 1rem;z-index:2}.skip:focus{left:0}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.note{margin:0;padding:.55rem 1rem;background:var(--surface);border-bottom:1px solid var(--border);text-align:center;font-size:.92rem}
header,main,footer{max-width:var(--max);margin:0 auto;padding:0 1rem}
header{padding-top:1.2rem}
h1{font-size:clamp(1.5rem,5.5vw,2.2rem);line-height:1.15;margin:.2em 0 .3em}
h2{font-size:1.2rem;margin:0 0 .6rem}h3{font-size:1.02rem;margin:0 0 .2rem}
.sub{color:var(--muted);margin:0 0 .4rem}.upd{color:var(--muted);font-size:.9rem;margin:0}
.badge{display:inline-block;border:2px solid var(--c1);border-radius:6px;padding:.05rem .5rem;font-size:.82rem;font-weight:700;letter-spacing:.04em;margin-right:.5rem;vertical-align:middle}
main{padding-bottom:2rem}
.kpis{list-style:none;margin:1.2rem 0;padding:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(10.5rem,1fr));gap:.8rem}
.kpi{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:.75rem .9rem;display:flex;flex-direction:column}
.kpi p{margin:0}.kl{color:var(--muted);font-size:.88rem}.kv{font-size:1.9rem;font-weight:700;line-height:1.15;font-variant-numeric:tabular-nums}
.unit{font-size:1rem;font-weight:400;color:var(--muted);margin-left:.2rem}
.delta{font-size:.88rem;font-variant-numeric:tabular-nums}.delta.good{color:var(--good)}.delta.bad{color:var(--bad)}.delta.flat{color:var(--muted)}
.dl{color:var(--muted)}.spark{margin-top:.4rem;width:5rem;height:auto}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,22rem),1fr));gap:1rem;margin:1rem 0}
.card{background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:.9rem 1rem;margin:0}
section.card{margin:1rem 0}
.cap,.ylab{color:var(--muted);font-size:.88rem;margin:.1rem 0 .4rem}.ylab{margin:.3rem 0 0}
.chart{display:block;width:100%;max-width:34rem;height:auto;margin:0 auto}
.legend{list-style:none;display:flex;flex-wrap:wrap;gap:.2rem 1rem;padding:0;margin:.3rem 0;font-size:.88rem}
.legend li{display:flex;align-items:center;gap:.35rem}.sw{flex:none}
.tick,.val,.endl,.axl{font:12px var(--font);fill:var(--muted)}.val{fill:var(--text)}.axl{font-size:12px}
.endl{font-weight:700}
.grid{stroke:var(--grid);stroke-width:1}.axis{stroke:var(--muted);stroke-width:1}
.ln{fill:none;stroke-width:2.4;stroke-linejoin:round;stroke-linecap:round}
.s0{--c:var(--c0)}.s1{--c:var(--c1)}.s2{--c:var(--c2)}.s3{--c:var(--c3)}
.ln,.m{stroke:var(--c)}.m{fill:var(--c);stroke:var(--bg);stroke-width:1}
.endl{fill:var(--c)}
.bar{fill:var(--c);stroke:var(--c);stroke-width:1.5}
.pbg{fill:var(--surface)}.pf{fill:var(--c)}
details.data{margin-top:.5rem;font-size:.9rem}summary{cursor:pointer;color:var(--accent)}
.tw{overflow-x:auto}.tw:focus-visible{outline-offset:-3px}
table{width:100%;border-collapse:collapse;font-size:.93rem;font-variant-numeric:tabular-nums}
caption{text-align:left;color:var(--muted);padding-bottom:.4rem;font-size:.88rem}caption.sr{position:absolute}
th,td{padding:.45rem .6rem;border-bottom:1px solid var(--border);text-align:left;white-space:nowrap}
thead th{border-bottom:2px solid var(--muted);font-size:.85rem}tbody th{font-weight:600}
.right,.num{text-align:right}.center{text-align:center}
footer{padding-bottom:2.5rem;color:var(--muted);font-size:.9rem}
@media (max-width:30rem){.kv{font-size:1.6rem}header,main,footer{padding-left:.75rem;padding-right:.75rem}.card{padding:.75rem}}
@page{size:A4;margin:14mm}
@media print{
:root{color-scheme:light;--bg:#fff;--surface:#fff;--text:#000;--muted:#333;--border:#999;--grid:#ccc;--accent:#000;--c0:#0072B2;--c1:#D55E00;--c2:#007a5a;--c3:#B0508A;--good:#000;--bad:#000}
body{font-size:10.5pt;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.skip,details.data,.note a:after{display:none}
.note{border:1px solid #999;text-align:left;background:#fff}
.card,.kpi{break-inside:avoid;border-color:#999}
.grid2{grid-template-columns:1fr 1fr}.kpis{grid-template-columns:repeat(4,1fr)}
.chart{max-width:100%}.tw{overflow:visible}th,td{white-space:normal}
a{text-decoration:none;color:#000}
h2,h3{break-after:avoid}
}
"""


def build(d):
    lang = d.get("lang", "en")
    title = d["title"]
    desc = d.get("description") or d.get("subtitle") or title
    head = ['<meta charset="utf-8">', '<meta name="viewport" content="width=device-width, initial-scale=1">',
            "<title>%s</title>" % E(title), '<meta name="description" content="%s">' % E(desc),
            '<meta property="og:title" content="%s">' % E(title), '<meta property="og:description" content="%s">' % E(desc),
            '<meta property="og:type" content="website">', '<meta name="color-scheme" content="light dark">']
    if d.get("site_url"):
        head += ['<meta property="og:url" content="%s">' % E(d["site_url"]), '<link rel="canonical" href="%s">' % E(d["site_url"])]
    head += ['<link rel="icon" href="favicon.png" type="image/png" sizes="48x48">', "<style>%s</style>" % CSS]
    b = ['<a class="skip" href="#main">Skip to content</a>']
    if d.get("note"):
        n = E(d["note"])
        if d.get("note_url"): n += ' <a href="%s">%s</a>' % (E(d["note_url"]), E(re.sub(r"^https?://", "", d["note_url"]).rstrip("/")))
        b.append('<p class="note" role="note">%s</p>' % n)
    sub = '<p class="sub">%s</p>' % E(d["subtitle"]) if d.get("subtitle") else ""
    upd = '<p class="upd">%sUpdated %s</p>' % ('<span class="badge">SAMPLE DATA</span>' if d.get("sample") else "", E(d["updated"])) if d.get("updated") else (
        '<p class="upd"><span class="badge">SAMPLE DATA</span></p>' if d.get("sample") else "")
    b.append("<header><h1>%s</h1>%s%s</header>" % (E(title), sub, upd))
    b.append('<main id="main">')
    if d.get("kpis"):
        b.append('<ul class="kpis" aria-label="Key figures">%s</ul>' % "".join(kpi(k, i) for i, k in enumerate(d["kpis"])))
    charts = []
    if d.get("line_chart"): charts.append(figure("line", d["line_chart"], "lc"))
    if d.get("bar_chart"): charts.append(figure("bar", d["bar_chart"], "bc"))
    if charts: b.append('<div class="grid2">%s</div>' % "".join(charts))
    if d.get("table"): b.append(table(d["table"]))
    b.append("</main>")
    foot = d.get("footer", "")
    b.append("<footer><p>%s</p></footer>" % E(foot) if foot else "")
    return '<!doctype html>\n<html lang="%s">\n<head>\n%s\n</head>\n<body>\n%s\n</body>\n</html>\n' % (E(lang), "\n".join(head), "\n".join(x for x in b if x))


# ---------------------------------------------------------------- publishing
NAME_RE = re.compile(r"^[a-z0-9-]{3,32}$")


class ApiError(Exception):
    pass


class UsageError(ApiError):
    pass


def api(base, method, path, key=None, body=None, raw=None, headers=None):
    h = {"User-Agent": "agent-sites-template-publish/1"}
    h.update(headers or {})
    data = None
    if key: h["Authorization"] = "Bearer " + key
    if body is not None:
        data = json.dumps(body).encode(); h["Content-Type"] = "application/json"
    elif raw is not None:
        data = raw
    req = urllib.request.Request(base.rstrip("/") + path, data=data, method=method, headers=h)
    try:
        r = urllib.request.urlopen(req, timeout=30)
    except urllib.error.HTTPError as e:
        r = e
    except (urllib.error.URLError, OSError) as e:
        raise ApiError("cannot reach %s: %s" % (base, getattr(e, "reason", e)))
    txt = r.read().decode("utf-8", "replace")
    try: js = json.loads(txt)
    except ValueError: js = None
    return r.status, js, {k.lower(): v for k, v in r.headers.items()}


def err_text(status, js):
    if isinstance(js, dict):
        return "HTTP %d: %s" % (status, js.get("message") or js.get("error") or js)
    return "HTTP %d" % status


def site_url_from(resp, name):
    if isinstance(resp, dict):
        for k in ("url", "site_url"):
            if isinstance(resp.get(k), str): return resp[k]
        s = resp.get("site")
        if isinstance(s, dict):
            for k in ("url", "site_url"):
                if isinstance(s.get(k), str): return s[k]
    return None


def guess_url(base, name):
    """Fallback live URL when the API does not return one: NAME.<host of the API base>."""
    host = re.sub(r"^https?://", "", base.rstrip("/")).split("/")[0]
    host = host[4:] if host.startswith("www.") else host
    return "%s://%s.%s/" % ("https" if base.startswith("https") else "http", name, host)


def publish(base, key, name, files, save_key):
    """files: {path: bytes}. Returns the live URL."""
    if not key:
        # No key: one call creates account + site + files. Text files go as strings, binary as base64.
        payload = {}
        for p, b in files.items():
            try: payload[p] = b.decode("utf-8")
            except UnicodeDecodeError: payload[p] = {"base64": base64.b64encode(b).decode()}
        body = {"files": {p: v for p, v in payload.items() if isinstance(v, str)}}
        if name: body["name"] = name
        st, js, _ = api(base, "POST", "/api/v1/quickstart", body=body)
        if st not in (200, 201) or not isinstance(js, dict):
            raise ApiError("quickstart failed: " + err_text(st, js))
        new_key = js.get("api_key")
        # binary files (the favicon) cannot go in the JSON files map: upload them with the new key
        site = js.get("site") if isinstance(js.get("site"), dict) else {}
        sname = js.get("name") or site.get("name") or name
        if not sname and site_url_from(js, None):
            sname = re.sub(r"^https?://([^.]+)\..*$", r"\1", site_url_from(js, None))
        for p, b in files.items():
            if p in body["files"]: continue
            st2, js2, _ = api(base, "PUT", "/api/v1/sites/%s/files/%s" % (sname, p), key=new_key, raw=b,
                              headers={"Content-Type": "image/png"})
            if st2 not in (200, 201): print("warning: could not upload %s (%s)" % (p, err_text(st2, js2)), file=sys.stderr)
        if new_key:
            print("=" * 64, file=sys.stderr)
            print("YOUR API KEY (shown once, save it now; it is how you update this site):", file=sys.stderr)
            print("  " + new_key, file=sys.stderr)
            if save_key:
                try:
                    fd = os.open(save_key, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                    with os.fdopen(fd, "w") as f: f.write(new_key + "\n")
                    print("  (also written to %s, mode 600)" % save_key, file=sys.stderr)
                except OSError as e:
                    print("  could not write %s: %s" % (save_key, e), file=sys.stderr)
            else:
                print("  Next time: AGENT_SITES_KEY=<key> python3 publish.py --name %s" % sname, file=sys.stderr)
            print("=" * 64, file=sys.stderr)
        return site_url_from(js, sname) or guess_url(base, sname)
    # with a key
    if not name:
        raise UsageError("with AGENT_SITES_KEY set, give a site name: --name NAME or \"site_name\" in dashboard.json")
    st, js, _ = api(base, "GET", "/api/v1/sites/" + name, key=key)
    if st == 404:
        st, js, _ = api(base, "POST", "/api/v1/sites", key=key, body={"name": name})
        if st not in (200, 201): raise ApiError("cannot create site %r: %s" % (name, err_text(st, js)))
    elif st in (401, 403):
        raise ApiError("the key was refused (%s) or site %r belongs to someone else" % (err_text(st, js), name))
    elif st != 200:
        raise ApiError("cannot look up site %r: %s" % (name, err_text(st, js)))
    url = site_url_from(js, name)
    st, ljs, _ = api(base, "GET", "/api/v1/sites/%s/files" % name, key=key)
    etags = ljs.get("etags", {}) if st == 200 and isinstance(ljs, dict) else {}
    for p, b in files.items():
        h = {"Content-Type": "image/png" if p.endswith(".png") else "text/html; charset=utf-8"}
        h["If-Match"] = etags[p] if p in etags else None
        if h["If-Match"] is None: del h["If-Match"]
        st, js, _ = api(base, "PUT", "/api/v1/sites/%s/files/%s" % (name, p), key=key, raw=b, headers=h)
        if st == 412:
            st, g, _ = api(base, "GET", "/api/v1/sites/%s/files/%s" % (name, p), key=key)
            if st == 200 and isinstance(g, dict) and g.get("encoding") != "base64" and g.get("content") == b.decode("utf-8", "replace"):
                continue  # an earlier try already landed
            raise ApiError("%s was changed by someone else since the last read (412). Not overwritten. "
                           "Check the site, then run again." % p)
        if st not in (200, 201): raise ApiError("upload of %s failed: %s" % (p, err_text(st, js)))
    return url or guess_url(base, name)


def main():
    ap = argparse.ArgumentParser(description="Build dashboard.json into a page and publish it on Agent Sites")
    ap.add_argument("--in", dest="src", default="dashboard.json", help="input JSON (default dashboard.json)")
    ap.add_argument("--name", help="site name, 3-32 chars a-z 0-9 - (else JSON site_name, else random)")
    ap.add_argument("--dry-run", action="store_true", help="build into ./out, no network")
    ap.add_argument("--check", action="store_true", help="validate only")
    ap.add_argument("--save-key", metavar="FILE", help="write a newly created API key to FILE (mode 600)")
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    def bad(c): raise ValueError("%s is not valid JSON" % c)
    try:
        with open(a.src, encoding="utf-8") as f:
            d = json.load(f, parse_constant=lambda c: bad(c))
    except (OSError, ValueError) as e:
        print("cannot read %s: %s" % (a.src, e), file=sys.stderr); return 2
    errs = validate(d)
    name = a.name or (d.get("site_name") if isinstance(d, dict) else None) or None
    if name is not None and not (isinstance(name, str) and NAME_RE.match(name)):
        errs.append("site name %r: use 3-32 characters from a-z, 0-9 and -" % (name,))
    if errs:
        print("%s has %d problem(s):" % (a.src, len(errs)), file=sys.stderr)
        for e in errs[:50]: print("  - " + e, file=sys.stderr)
        return 1
    if a.check:
        print("ok: %s is valid" % a.src); return 0
    page = build(d)
    try:
        with open(os.path.join(here, "favicon.png"), "rb") as f: icon = f.read()
    except OSError as e:
        print("cannot read favicon.png: %s" % e, file=sys.stderr); return 2
    files = {"index.html": page.encode("utf-8"), "favicon.png": icon}
    if a.dry_run:
        try:
            os.makedirs("out", exist_ok=True)
            for p, b in files.items():
                with open(os.path.join("out", p), "wb") as f: f.write(b)
        except OSError as e:
            print("cannot write ./out: %s" % e, file=sys.stderr); return 2
        print("dry run: wrote ./out/index.html (%d bytes) and ./out/favicon.png; nothing was sent" % len(files["index.html"]))
        return 0
    base = os.environ.get("AGENT_SITES_API", "https://agentsites.org")
    key = os.environ.get("AGENT_SITES_KEY") or None
    try:
        url = publish(base, key, name, files, a.save_key)
    except ApiError as e:
        print("error: %s" % e, file=sys.stderr); return 2 if isinstance(e, UsageError) else 3
    print("Live: " + url)
    return 0


if __name__ == "__main__":
    sys.exit(main())
