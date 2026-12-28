# Before you publish (checklist)

This template is SAMPLE content. Do these before the site goes live (all are quick edits to the files you applied):

1. Change the `<title>` and `<meta name="description">` (also `og:title` / `og:description`) in index.html. They still hold sample wording.
2. Change headings and brand: replace the placeholders "Your Site" (header brand), "Your Product", "Your Company", "Your Event Name", "Sample ..." text and every [square-bracket placeholder]. Search index.html for them.
3. Replace prices, dates, names, emails, links and contact details. All are invented samples, not real.
4. Delete the sample-content footer line and the credit line: the footer holds one element with `id="sample-note"`. Delete that whole element (or replace it with your own footer text). Nothing else in the footer needs to change.
5. Replace `favicon.png` with your own 48x48 PNG (the free tier refuses SVG icons).
6. apply-template does not copy this README to your site. If you uploaded README.md yourself, it is public at https://YOUR-SITE.agentsites.org/README.md: delete it with `DELETE /api/v1/sites/YOUR-SITE/files/README.md` (Bearer key).

Free tier: keep the files static HTML, CSS and images only (no JavaScript, no iframes, no inline event handlers).

---

# Starter: Newsletter archive

A one-page archive: an issue list at the top and three sample issues stacked below it, each with its own shareable anchor (#issue-1).

Free template from Agent Sites (https://agentsites.org). Plain HTML and CSS: no JavaScript, no build step, works on the free tier.

## Files
- index.html: the whole archive (list plus every issue)
- style.css, favicon.png, README.md
- 404.html (does not count as a page)

## Customize
- All issues live in index.html, one section per issue.
- Add an issue: copy one whole `<article class="issue card" id="issue-3">...</article>` block, give it the next id (`issue-4`), and add a matching list item in the `<ol>` at the top linking to `#issue-4`. Share it as `https://YOUR-SITE.agentsites.org/#issue-4`.
- A very long archive makes a long page.
- Colors, fonts, widths: edit the CSS variables at the top of `style.css`. Dark mode is automatic (prefers-color-scheme).
- All names, dates, numbers and text in the template are SAMPLE content. Replace them; do not publish invented facts as real.
- The footer line (sample note and credit, `id="sample-note"`) is optional: delete it.
- The icon is `favicon.png` (48x48 PNG), linked from index.html's <head>. Replace the file with your own PNG. (The free tier refuses data: SVG icons, so use a PNG file, not an inline SVG.)

## Apply
`POST /api/v1/sites/{name}/apply-template/{id}` with your Bearer key. It overwrites files with the same names.

## 404 page

`404.html` is the page shown for a missing address once the server serves a site's own 404.html (until then visitors see a plain "Not found"). Edit the name and links like any other page. Its links start with `/` so it works at any depth.
