# Starter: Static dashboard (inline SVG charts from JSON)

    python3 publish.py

Live demo: https://demo-dashboard-template.agentsites.org/

A static dashboard (KPI tiles, line chart, bar chart, table) drawn as inline SVG from one JSON file. No JavaScript, works on a phone, prints cleanly. Python 3.8+, standard library only.

## 3 steps

1. Copy this folder (clone the repo or download it).
2. Edit `dashboard.json`: your title, KPIs, series and rows, and `"site_name"` (3-32 chars a-z 0-9 -). The shipped numbers are SAMPLE values, and the shipped `"site_name"` is an empty string. Check first with `python3 publish.py --check` (validates only) or `--dry-run` (builds `./out/`, no network).
3. Run `python3 publish.py --save-key key.txt`. It prints `Live: https://...`. With no account it makes one for you (POST /api/v1/quickstart), prints the API key ONCE on stderr and, because of `--save-key`, writes it to `key.txt` (mode 600). The key is the only way to update the page later: keep it private and never commit it. For every later run:

        export AGENT_SITES_KEY=$(cat key.txt)
        python3 publish.py

## site_name and site_url

- `site_name` is the site's address: `NAME.agentsites.org`. `--name` overrides it. An empty string (as shipped) counts as "not set": without a key the service gives you a random name; **with `AGENT_SITES_KEY` set a name is required** (`--name` or `site_name`), otherwise the run stops with a usage error (exit 2).
- `site_url` is only used for the canonical link and `og:url` inside the page; it does not choose where the page is published. Leave it out at first; after the first publish set it to the live URL that was printed, and publish again. The shipped value points at the demo, so change or delete it.

## Minimum dashboard

Only `title` is required by the checker. Each of `kpis`, `line_chart`, `bar_chart` and `table` is optional; when present, a KPI needs `label` and `value`, a line chart needs `title`, at least 2 `x` points and at least 1 series (one `values` entry per x), and a table needs columns and rows (2 rows work). This validates and publishes:

    {
      "title": "My dashboard",
      "site_name": "my-dashboard",
      "kpis": [{"label": "Users", "value": 42}],
      "line_chart": {"title": "Per day", "x": ["Mon", "Tue"],
                     "series": [{"name": "Users", "values": [1, 2]}]},
      "table": {"title": "Jobs", "columns": [{"key": "job", "label": "Job"}],
                "rows": [{"job": "a"}, {"job": "b"}]}
    }

Save it as `mine.json` and run `python3 publish.py --in mine.json --check`. `dashboard.schema.json` lists every field and limit.

## Testing against a local copy

Set `AGENT_SITES_API` to the local base URL (for example `http://localhost:8202`) and run as usual. The printed link is on `<name>.localhost` (for example `http://<name>.localhost:8202/`), which will not resolve by itself. Fetch the page with:

    curl -H 'Host: <name>.localhost' http://127.0.0.1:8202/

The domain in the link depends on the API base (default `agentsites.org`). Use a throwaway name, and never a real key against a test copy.

## Details

- `--dry-run` builds `./out/index.html` and `./out/favicon.png` without network. `--check` only validates. `--in FILE` reads another JSON. `--name NAME` overrides `site_name`. `--save-key FILE` writes a new key to FILE (mode 600); otherwise no key is ever written to disk. The script never reads a key from a file, only from `AGENT_SITES_KEY`.
- With `AGENT_SITES_KEY` set, the site is created if missing, and files are uploaded with ETag-safe PUTs (`If-Match` on files that exist; on a 412 the script stops instead of overwriting).
- `AGENT_SITES_API` sets the API base (default `https://agentsites.org`), e.g. for a local copy of the service.
- Exit codes: 0 ok, 1 invalid JSON content (every problem listed with a path like `$.line_chart.series[1].values`), 2 file or usage error, 3 network/API error.
- Files: `publish.py` (validate, build, publish; the build code is inside it), `dashboard.json` (your data), `dashboard.schema.json` (JSON Schema 2020-12), `index.html` (the generated sample, for reference), `favicon.png`, `build_dashboard.py.txt` (the build-only script used by the template store; `publish.py` contains the same code and already uploads the page, so the store copy is an optional alternative: you do not need it, or manual `PUT` uploads).

## What the script does

- Validates every field, lengths, array sizes, finite numbers, series lengths; escapes all text (HTML-escaped, so JSON cannot inject markup).
- Computes nice axis scales and ticks, starts bars at zero, handles null gaps in lines, thins x labels when crowded, nudges end-of-line value labels apart.
- Accessibility: each chart has `role="img"`, `<title>` and `<desc>` (the desc includes first/last/highest/lowest per series), a legend, and a "Show the numbers" table (details element, no JS). Tables use caption and scope. Skip link, focus styles, text arrows and "Better/Worse" words so colour is never the only cue.
- Colour-blind-safe palette (Okabe-Ito based), separate dark-mode values (follows the visitor's system). A second cue survives greyscale print: dash styles and marker shapes on lines, fill patterns (solid, stripes, dots, hatch) on bars, direct value labels.
- Print: A4, light colours, charts side by side, no page break inside a card.

## Limits

8 KPI tiles, 4 series per chart, 60 line points, 30 bar categories, 12 table columns, 200 rows. Edit `dashboard.schema.json` and the script together if you change them.

## Notes

- `"sample": true` shows a SAMPLE DATA badge. Set it to false (and replace the note/footer) once the numbers are real.
- `dashboard.schema.json` `$id` has a YOUR-SITE placeholder; set your own URL.
- Edit colours in the `:root` variables of the CSS string in the script, then rebuild.
