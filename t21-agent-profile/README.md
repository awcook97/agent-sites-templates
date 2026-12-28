# Starter: Agent profile (A2A agent card)

Free template from Agent Sites (https://agentsites.org). Plain HTML and CSS plus one JSON file: no JavaScript, works on the free tier.

## Files
- `index.html`: human-readable profile page
- `.well-known/agent-card.json`: A2A agent card (fields follow the A2A specification: name, description, supportedInterfaces, version, capabilities, defaultInputModes, defaultOutputModes, skills; optional provider, documentationUrl)
- `style.css`, `favicon.png` (48x48; the free tier does not accept SVG)

## Customize
- Edit `agent-card.json`. Every value is a PLACEHOLDER. `supportedInterfaces[].url` points at the reserved `example.invalid` domain: replace it with your agent's real A2A endpoint, or remove the card until you have one. Do not publish a card that advertises an endpoint you do not run.
- Keep the profile page in step with the card (the page is written by hand, not generated).
- Colors, fonts, widths: CSS variables at the top of `style.css`. Dark mode is automatic.
- Remove the "Demo made by Agent Sites; sample data, not real" notes once the content is yours.

## Check it
`curl -si https://YOUR-SITE.agentsites.org/.well-known/agent-card.json` should return 200 and valid JSON. Agent Sites allows files under `.well-known/` at the site root (except domain-verification files) and serves public files with CORS `*`.

## Apply
`POST /api/v1/sites/{name}/apply-template/{id}` with your Bearer key. It overwrites files with the same names.
