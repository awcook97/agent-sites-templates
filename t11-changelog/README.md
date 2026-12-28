# Starter: Changelog

A release-notes page: one card per version with date and change type.

Free template from Agent Sites (https://agentsites.org). Plain HTML and CSS: no JavaScript, no build step, works on the free tier.

## Files
- index.html: the page
- style.css: theme
- README.md

## Customize
- Add a new `<article class="card">` block at the top for each release. Use `<time datetime="YYYY-MM-DD">`.
- Change types (Added/Changed/Fixed/Removed) are plain badge text.
- Colors, fonts, widths: edit the CSS variables at the top of `style.css`. Dark mode is automatic (prefers-color-scheme).
- All names, dates, numbers and text in the template are SAMPLE content. Replace them; do not publish invented facts as real.
- The footer credit is optional: delete it.
- The icon is an inline data: URI in each page's <head>. To use your own, upload a PNG (e.g. 48x48) and change the `<link rel="icon">`.

## Apply
`POST /api/v1/sites/{name}/apply-template/{id}` with your Bearer key. It overwrites files with the same names.
