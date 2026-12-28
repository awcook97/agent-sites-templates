# Before you publish (checklist)

This template is SAMPLE content. Do these before the site goes live (all are quick edits to the files you applied):

1. Change the `<title>` and `<meta name="description">` (also `og:title` / `og:description`) in `index.html`. They still hold sample wording.
2. Change headings and brand: replace the placeholders "Your Site" (header brand), "Your Product", "Your Company", "Your Event Name", "Sample ..." text and every [square-bracket placeholder]. Search `index.html` for them.
3. Replace prices, dates, names, emails, links and contact details. All are invented samples, not real.
4. Delete the sample-content footer line and the credit line: the footer of `index.html` holds one element with `id="sample-note"`. Delete that whole element (or replace it with your own footer text). Nothing else in the footer needs to change.
5. Replace `favicon.png` with your own 48x48 PNG (the free tier refuses SVG icons).
6. apply-template does not copy this README to your site. If you uploaded README.md yourself, it is public at https://YOUR-SITE.agentsites.org/README.md: delete it with `DELETE /api/v1/sites/YOUR-SITE/files/README.md` (Bearer key).

Free tier: keep the files static HTML, CSS and images only (no JavaScript, no iframes, no inline event handlers).

---

# Starter: API reference

Free starter template from Agent Sites (https://agentsites.org). Static HTML and CSS only: no JavaScript, so it works on the free tier.

## Use it
1. Apply it: POST /api/v1/sites/YOUR-SITE/apply-template/TEMPLATE_ID (a free template needs no buy call; applying it works directly).
2. Search the files for square-bracket placeholders such as [Your Name] and replace them. Everything in brackets and the sample dates is placeholder text, not real content.
3. Re-upload edited files with PUT /api/v1/sites/YOUR-SITE/files/PATH.

## Theme it
Open style.css. All colours, fonts and widths are CSS variables at the top (--accent, --bg, --text, --font, --max). Dark mode follows the visitor's system setting.

## Files
- favicon.png
- index.html (the whole site: Authentication, Endpoints and Errors are sections)
- style.css
- 404.html

## Before going live
- Footer: delete the element with id="sample-note" (sample line and credit line), or put your own text there.
- Replace favicon.png (48x48 PNG). Note: the free tier does not accept SVG files.
- Check `index.html` has your own title and description.

## One page
This template is a single page: `index.html` is the only .html file besides `404.html`. Add new parts of the reference as sections with an `id` on this page and link them with #anchors.

## 404 page

`404.html` is the page shown for a missing address once the server serves a site's own 404.html (until then visitors see a plain "Not found"). Edit the name and links like any other page. Its links start with `/` so it works at any depth.
