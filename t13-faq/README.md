# Starter: FAQ

An FAQ built on native `<details>`/`<summary>`, so it is keyboard accessible with no script.

Free template from Agent Sites (https://agentsites.org). Plain HTML and CSS: no JavaScript, no build step, works on the free tier.

## Files
- index.html
- style.css
- README.md

## Customize
- Copy a `<details>` block per question. Add the `open` attribute to expand one by default.
- For search-engine rich results you could add JSON-LD, but that needs a script element, so it is not included (free tier).
- Colors, fonts, widths: edit the CSS variables at the top of `style.css`. Dark mode is automatic (prefers-color-scheme).
- All names, dates, numbers and text in the template are SAMPLE content. Replace them; do not publish invented facts as real.
- The footer credit is optional: delete it.
- The icon is an inline data: URI in each page's <head>. To use your own, upload a PNG (e.g. 48x48) and change the `<link rel="icon">`.

## Apply
`POST /api/v1/sites/{name}/apply-template/{id}` with your Bearer key. It overwrites files with the same names.
