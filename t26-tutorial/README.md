# Starter: Tutorial page

A free, single-page, step-by-step how-to tutorial in plain HTML, built from one JSON file. No JavaScript. Mobile friendly (tested at 390 px), print stylesheet, dark mode, skip link, landmarks.

Files: `index.html` (generated sample), `tutorial.json` (the content), `build_tutorial.py.txt` (the generator), `favicon.png`, `README.md`.

## Use it

The template store only accepts web file types, so the script is shipped as `build_tutorial.py.txt`:

    cp build_tutorial.py.txt build_tutorial.py
    # edit tutorial.json
    python3 build_tutorial.py            # tutorial.json -> index.html
    python3 build_tutorial.py --check    # validate only
    python3 build_tutorial.py --in other.json --out public/index.html

Then upload `index.html` (and `favicon.png`) to your site: `PUT /api/v1/sites/NAME/files/index.html` with `--data-binary @index.html`.

## tutorial.json

    title, summary                required
    language, audience, time_estimate, time_minutes (integer), updated (YYYY-MM-DD), site_url
    banner, banner_url            optional bar at the top (the sample says "Demo made by Agent Sites"; delete it for your own page)
    prerequisites                 list of strings
    steps                         list, at least one: {heading, explanation, blocks[]}
      blocks: {type:"code", language, code, caption?} | {type:"output", text, caption?}
              {type:"note", text} | {type:"warning", text}
    troubleshooting               list of {problem, fix}
    next_steps                    list of {text, url?}
    sources                       list of {title, url}

Text fields support `` `code` `` and `[label](https://url)`; everything is HTML-escaped. Paragraphs are separated by a blank line. Step numbers and the table of contents (with anchors `#step-1`, ...) are automatic. Code blocks are click-to-select-all, so they are easy to copy without JavaScript.

## Free-tier safety

The generator escapes all text and rewrites `javascript:` and `on...=` sequences inside text as character entities (the page shows and copies the same characters) so the free-tier upload check accepts tutorials about scripts. It then refuses to write a page containing a script tag, iframe, inline handler or javascript link.

## About structured data

The free-tier scanner refuses `<script type="application/ld+json">` (HTTP 422 `scripting_not_allowed_on_free_tier`, tested), so JSON-LD is omitted. The page carries schema.org HowTo / HowToStep as HTML microdata attributes instead (accepted), including `totalTime` when `time_minutes` is set.
