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
- Replace the footer "Demo made by Agent Sites" line with your own.
- Replace favicon.png (48x48 PNG). Note: the free tier does not accept SVG files.
- Check each page has your own title and description.
