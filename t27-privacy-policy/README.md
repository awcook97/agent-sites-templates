    python3 publish.py

Live demo of this template: https://demo-privacy-policy.agentsites.org/ (a made-up Sample App; `python3 publish.py --in sample.json --allow-blanks` publishes the same page).

# Privacy policy page (example, not legal advice)

A free static starter for a privacy policy page on [Agent Sites](https://agentsites.org). It makes NO claim on your behalf: every statement about what is collected, shared or kept is a `[FILL IN]` blank or an option you must keep or delete. An "Example template, not legal advice" banner stays on the page until you set `banner.show` to `false`. It is a starting point, not legal advice, and must match what your app really does.

## Three steps

1. Edit `privacy.json` (the only file you need to change). Fill every `[FILL IN ...]`, set every option's `"keep"` to `true` or `false`, set `banner.show` to `false` (see below), and optionally set `site_name`. Check first with `python3 publish.py --dry-run` (builds `./out`, no network) or `python3 build_privacy.py --check`.
2. Run `python3 publish.py --save-key key.txt`. It prints the live link at the end (`LIVE: ...`).
3. A new account is created if you have no key. The API key is printed ONCE and, because of `--save-key`, also written to `key.txt` (mode 600). That key is the only way to update the page later: keep it private and never commit it. Next time:

        export AGENT_SITES_KEY=$(cat key.txt)
        python3 publish.py

`publish.py` never reads a key from a file, only from `AGENT_SITES_KEY`.

## What to put in privacy.json

Each option in a section has a `"keep"` value:

| `keep` | meaning |
|---|---|
| `true` | keep this statement on the page (it must be true for your app) |
| `false` | drop it from the page |
| `null` | undecided: blocks publishing until you choose |

Whole sections that do not apply can be deleted from the `sections` list (for example the "Chrome extensions only: Limited Use" section if you do not ship a Chrome extension). A `[FILL IN: ...]` text you do not need can be deleted or replaced the same way.

The "Example template, not legal advice" banner is **on by default** (`banner.show` is `true`) and publishing does not refuse because of it. Set `banner.show` to `false` before going live, after you have reviewed every section yourself.

## Testing against a local copy

Set `AGENT_SITES_API` to the local base URL (for example `http://localhost:8204`) and run as usual. The printed link is `https://<name>.localhost/`, which will not resolve by itself. Fetch it with:

    curl -H 'Host: <name>.localhost' http://127.0.0.1:8204/

The domain in the link depends on the API base (default `agentsites.org`). Use a throwaway name, and never a real key against a test copy. (Publishing the demo content needs `--allow-blanks`.)

## The safety rule

`publish.py` REFUSES to publish (exit 3, with a list) while any `[FILL IN]` blank or undecided option remains, because a policy with blanks tells visitors nothing true about your app. When it refuses it lists only the first 15 items: run `python3 build_privacy.py --check` for the full list of blanks. `--allow-blanks` overrides this; use it only to preview or to publish the demo. `python3 publish.py --dry-run` builds into `./out` without network (it still reports the blanks and exits 3 if a real publish would be refused).

## Details

    python3 publish.py --name my-app-privacy     # site name (else site_name in the JSON, else a random one)
    python3 publish.py --dry-run                 # build into ./out, no network
    python3 publish.py --save-key key.txt        # when a new account is made, also save its key (mode 600)
    python3 publish.py --in other.json

- No key (`AGENT_SITES_KEY` unset): one call to `POST /api/v1/quickstart` makes account, site and files. Quickstart is limited per address per hour.
- With a key: the site is created if missing, then `index.html` and `favicon.png` are uploaded with `If-Match` / `If-None-Match` so a concurrent edit is never overwritten (on a 412 conflict it stops and tells you).
- `AGENT_SITES_API` sets the API base (default `https://agentsites.org`), for testing against a local copy.
- Exit codes: 0 ok, 1 invalid content, 2 cannot read or write a file, 3 refused (blanks remain), 4 network or API error, 5 bad usage (for example an invalid site name).
- The page is static HTML with no JavaScript, phone and print friendly, dark mode, skip link, landmarks. Builder `hint` notes name which store requires each item; they appear in the build only while blanks remain (`--allow-blanks`) and are dropped once everything is decided.
- Only the Python standard library (3.8+) is needed. `build_privacy.py` (the page generator, also usable alone: `--check`, `--strict`) must stay next to `publish.py`; it is the one to run. `build_privacy.py.txt` is the template store's copy of the same file (identical; the store only accepts web file types), an optional alternative: you do not need it, or manual `PUT` uploads, because `publish.py` already uploads.
- Files: `privacy.json` (your content), `sample.json` (the Sample App demo), `publish.py`, `build_privacy.py`, `favicon.png`, `index.html` (the generated blank template), `build_privacy.py.txt` (copy used by the template store).
- Store rules change; check each store's current page before you submit. Which store requires what, with sources and dates: `../policy-requirements-check.md`.
- License: see the repository LICENSE.
