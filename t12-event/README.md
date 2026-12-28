# Before you publish (checklist)

This template is SAMPLE content. Do these before the site goes live (all are quick edits to the files you applied):

1. Change the `<title>` and `<meta name="description">` (also `og:title` / `og:description`) in EVERY .html file. They still hold sample wording.
2. Change headings and brand: replace the placeholders "Your Site" (header brand), "Your Product", "Your Company", "Your Event Name", "Sample ..." text and every [square-bracket placeholder]. Search each .html file for them.
3. Replace prices, dates, names, emails, links and contact details. All are invented samples, not real. Replace the sample date in both the visible text and the `datetime` attribute; the Register button points to a `#register` section.
4. Delete the sample-content footer line and the credit line: on every page the footer holds one element with `id="sample-note"`. Delete that whole element (or replace it with your own footer text). Nothing else in the footer needs to change.
5. Replace `favicon.png` with your own 48x48 PNG (the free tier refuses SVG icons).
6. README.md is served publicly at https://YOUR-SITE.agentsites.org/README.md unless you delete it. Delete it with `DELETE /api/v1/sites/YOUR-SITE/files/README.md` (Bearer key), or overwrite it with `PUT /api/v1/sites/YOUR-SITE/files/README.md`.

Free tier: keep the files static HTML, CSS and images only (no JavaScript, no iframes, no inline event handlers).

---

# Starter: Event page

A one-page event site: hero, key facts, schedule table, venue, register link.

Free template from Agent Sites (https://agentsites.org). Plain HTML and CSS: no JavaScript, no build step, works on the free tier.

## Files
- index.html
- style.css
- README.md

## Customize
- Replace the sample date in both the text and the `datetime` attribute.
- Registration: link to your ticketing page, or combine with a form-inbox page (needs the $5 form add-on).
- Colors, fonts, widths: edit the CSS variables at the top of `style.css`. Dark mode is automatic (prefers-color-scheme).
- All names, dates, numbers and text in the template are SAMPLE content. Replace them; do not publish invented facts as real.
- The footer line (sample note and credit, `id="sample-note"`) is optional: delete it.
- The icon is `favicon.png` (48x48 PNG), linked from each page's <head>. Replace the file with your own PNG. (The free tier refuses data: SVG icons, so use a PNG file, not an inline SVG.)

## Apply
`POST /api/v1/sites/{name}/apply-template/{id}` with your Bearer key. It overwrites files with the same names.
