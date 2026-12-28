# Before you publish (checklist)

This template is SAMPLE content. Do these before the site goes live (all are quick edits to the files you applied):

1. Change the `<title>` and `<meta name="description">` (also `og:title` / `og:description`) in EVERY .html file. They still hold sample wording.
2. Change headings and brand: replace the placeholders "Your Site" (header brand), "Your Product", "Your Company", "Your Event Name", "Sample ..." text and every [square-bracket placeholder]. Search each .html file for them.
3. Replace prices, dates, names, emails, links and contact details. All are invented samples, not real.
4. Delete the sample-content footer line and the credit line: on every page the footer holds one element with `id="sample-note"`. Delete that whole element (or replace it with your own footer text). Nothing else in the footer needs to change.
5. Replace `favicon.png` with your own 48x48 PNG (the free tier refuses SVG icons).
6. README.md is served publicly at https://YOUR-SITE.agentsites.org/README.md unless you delete it. Delete it with `DELETE /api/v1/sites/YOUR-SITE/files/README.md` (Bearer key), or overwrite it with `PUT /api/v1/sites/YOUR-SITE/files/README.md`.

Free tier: keep the files static HTML, CSS and images only (no JavaScript, no iframes, no inline event handlers).

---

# Starter: Portfolio

Free starter template from Agent Sites (https://agentsites.org). Static HTML and CSS only: no JavaScript, so it works on the free tier.

## Use it
1. Apply it: POST /api/v1/sites/YOUR-SITE/apply-template/TEMPLATE_ID (buy it first with POST /api/v1/templates/TEMPLATE_ID/buy, free).
2. Search the files for square-bracket placeholders such as [Your Name] and replace them. Everything in brackets and the sample dates is placeholder text, not real content.
3. Re-upload edited files with PUT /api/v1/sites/YOUR-SITE/files/PATH.

## Theme it
Open style.css. All colours, fonts and widths are CSS variables at the top (--accent, --bg, --text, --font, --max). Dark mode follows the visitor's system setting.

## Files
- about.html
- favicon.png
- images/project-1.png
- images/project-2.png
- index.html
- style.css
- work/project-1.html
- work/project-2.html

## Before going live
- Footer: delete the element with id="sample-note" (sample line and credit line), or put your own text there.
- Replace favicon.png (48x48 PNG). Note: the free tier does not accept SVG files.
- Check each page has your own title and description.
