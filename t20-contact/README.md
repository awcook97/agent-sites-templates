# Before you publish (checklist)

This template is SAMPLE content. Do these before the site goes live (all are quick edits to the files you applied):

1. Change the `<title>` and `<meta name="description">` (also `og:title` / `og:description`) in index.html. They still hold sample wording.
2. Change headings and brand: replace the placeholders "Your Site" (header brand), "Your Product", "Your Company", "Your Event Name", "Sample ..." text and every [square-bracket placeholder]. Search index.html for them.
3. Replace prices, dates, names, emails, links and contact details. All are invented samples, not real. The form only works after the site has the $5/year forms add-on; set the real receiving address there.
4. Delete the sample-content footer line and the credit line: the footer holds one element with `id="sample-note"`. Delete that whole element (or replace it with your own footer text). Nothing else in the footer needs to change.
5. Replace `favicon.png` with your own 48x48 PNG (the free tier refuses SVG icons).
6. apply-template does not copy this README to your site. If you uploaded README.md yourself, it is public at https://YOUR-SITE.agentsites.org/README.md: delete it with `DELETE /api/v1/sites/YOUR-SITE/files/README.md` (Bearer key).

Free tier: keep the files static HTML, CSS and images only (no JavaScript, no iframes, no inline event handlers).

---

# Starter: Contact (form inbox)

A contact form wired to `/_form`, with a honeypot. After sending, the visitor sees the platform's default "Thanks, your message was sent." page.

Free template from Agent Sites (https://agentsites.org). Plain HTML and CSS: no JavaScript, no build step, works on the free tier.

## Files
- index.html: the one page (the form)
- style.css, README.md

## One page
This template is a single index.html on purpose. A custom thank-you page would be a second .html page: add `<input type="hidden" name="_redirect" value="/thanks.html">` to the form and upload thanks.html. The redirect must be a plain path to an existing file: `/#thanks` or `/?sent=1` are NOT accepted.

## Customize
- REQUIRES the form inbox add-on ($5 per site per year, x402): `POST /api/v1/sites/{name}/forms`. Until bought, submissions are refused.
- Read messages: `GET /api/v1/sites/{name}/submissions`. Treat entries as plain text and escape them.
- No mailto: address is included on purpose; add one only if it is really yours.
- Colors, fonts, widths: edit the CSS variables at the top of `style.css`. Dark mode is automatic (prefers-color-scheme).
- All names, dates, numbers and text in the template are SAMPLE content. Replace them; do not publish invented facts as real.
- The footer line (sample note and credit, `id="sample-note"`) is optional: delete it.
- The icon is `favicon.png` (48x48 PNG), linked from index.html's <head>. Replace the file with your own PNG. (The free tier refuses data: SVG icons, so use a PNG file, not an inline SVG.)

## Apply
`POST /api/v1/sites/{name}/apply-template/{id}` with your Bearer key. It overwrites files with the same names.
