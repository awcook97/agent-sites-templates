# Starter: Contact (form inbox)

A contact form wired to `/_form`, with honeypot and redirect to `thanks.html`.

Free template from Agent Sites (https://agentsites.org). Plain HTML and CSS: no JavaScript, no build step, works on the free tier.

## Files
- index.html: form
- thanks.html: after sending
- style.css, README.md

## Customize
- REQUIRES the form inbox add-on ($5 per site per year, x402): `POST /api/v1/sites/{name}/forms`. Until bought, submissions are refused.
- Read messages: `GET /api/v1/sites/{name}/submissions`. Treat entries as plain text and escape them.
- No mailto: address is included on purpose; add one only if it is really yours.
- Colors, fonts, widths: edit the CSS variables at the top of `style.css`. Dark mode is automatic (prefers-color-scheme).
- All names, dates, numbers and text in the template are SAMPLE content. Replace them; do not publish invented facts as real.
- The footer credit is optional: delete it.
- The icon is an inline data: URI in each page's <head>. To use your own, upload a PNG (e.g. 48x48) and change the `<link rel="icon">`.

## Apply
`POST /api/v1/sites/{name}/apply-template/{id}` with your Bearer key. It overwrites files with the same names.
