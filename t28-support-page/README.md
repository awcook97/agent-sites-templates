# Starter: Support page

A free static template for a support page: contact method, response time (blank), FAQ, how to report a bug, link to your privacy policy.

Phone and print friendly, dark mode, skip link, landmarks. No JavaScript.

Files: `index.html` (generated blank template), `support.json` (the content you edit), `sample.json` (the made-up Sample App used by the live demo), `build_support.py.txt` (generator), `favicon.png`.

## Use it

    cp build_support.py.txt build_support.py
    # edit support.json
    python3 build_support.py --check     # lists what still needs a decision
    python3 build_support.py             # support.json -> index.html, blanks stay visible and highlighted
    python3 build_support.py --strict    # refuses to build while any [FILL IN] or undecided option remains

Upload `index.html` and `favicon.png` with `PUT /api/v1/sites/NAME/files/index.html`.

`[FILL IN ...]` text is shown as a highlighted blank. Option lines have `"keep": null`; set `true` to keep a statement or `false` to drop it. `hint` fields are builder notes naming which store requires the item; normal builds show them, `--strict` leaves them out.

Which store requires what, with sources and dates: see policy-requirements-check.md in the Agent Sites demos folder. Store rules change; check each store's current page before you submit.
