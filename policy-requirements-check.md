# Policy requirements check for templates t27 (privacy policy), t28 (support page), t29 (app landing page)

Checked on 2026-12-28 (UTC). Every row was read from the store's own page, fetched live with curl that day. Quotes are short exact phrases from the fetched text. Store rules change: re-check before you submit. These templates are starting points, not legal advice.

Fields: template fields are the JSON section ids in `privacy.json` (t27), `support.json` (t28) and `landing.json` (t29).

## Source pages

| Short name | URL | Page title as fetched |
|---|---|---|
| Slack | https://docs.slack.dev/slack-marketplace/slack-marketplace-app-guidelines-and-requirements/ | Submission guidelines and requirements |
| Play policy | https://support.google.com/googleplay/android-developer/answer/10144311?hl=en | User Data (Google Play Developer Policy Center) |
| Play Data safety | https://support.google.com/googleplay/android-developer/answer/10787469?hl=en | Provide information for Google Play's Data safety section |
| Meta terms | https://developers.facebook.com/terms/ | Meta Platform Terms (last updated February 3, 2026 on the page) |
| Meta settings | https://developers.facebook.com/documentation/development/create-an-app/app-dashboard/basic-settings (redirect target of /docs/development/create-an-app/app-dashboard/basic-settings/) | Basic Settings |
| Apple | https://developer.apple.com/app-store/review/guidelines/ | App Review Guidelines |
| Chrome policy | https://developer.chrome.com/docs/webstore/program-policies/privacy | Privacy Policies, Chrome Web Store Program Policies |
| Chrome FAQ | https://developer.chrome.com/docs/webstore/program-policies/user-data-faq | Updated Privacy Policy and Secure Handling Requirements (FAQ) |

## Privacy policy page (t27)

| Required item | Store | Source URL | Quoted phrase | Checked on | Template field |
|---|---|---|---|---|---|
| Public, non-PDF web page, not behind a login | Google Play | Play policy | "active, publicly accessible and non-geofenced URL (no PDFs)" | 2026-12-28 | Static HTML page (whole template) |
| Policy is non-editable | Google Play | Play policy | "is non-editable" | 2026-12-28 | Static page; the builder must not make it a wiki or doc anyone can edit (README, not enforced) |
| Public, crawlable, non-geoblocked URL, also entered in the app's settings | Meta | Meta terms (section 4a) | "active, publicly available, easily accessible (including by our crawlers), and non-geoblocked URL" | 2026-12-28 | Static page; `site_url` |
| Labelled as a privacy policy | Google Play | Play policy | "listed as \"privacy policy\" in title" | 2026-12-28 | `title`, `heading` ("Privacy policy for ...") |
| Developer identity (name or app named) | Google Play | Play policy | "Developer information and a privacy point of contact" and "must appear in the privacy policy or the app must be named" | 2026-12-28 | section `developer` (legal name, country or address, apps covered, website) |
| Privacy contact: email or web form; address alone not enough | Slack | Slack | "At a minimum should be an email address or a webform" and "A physical address alone is not sufficient" | 2026-12-28 | section `contact` (privacy contact field) |
| Privacy contact or inquiry mechanism | Google Play | Play policy | "a privacy point of contact or a mechanism to submit inquiries" | 2026-12-28 | section `contact` |
| What data is collected | Slack | Slack | "What data is collected." | 2026-12-28 | section `data-collected` (options) |
| Data received but never used must be stated | Slack | Slack | "If your app receives data but never uses it, this must be stated" | 2026-12-28 | `data-collected` option "receives this data ... but does not use or store it" |
| Types of data accessed, collected, used, shared; parties shared with | Google Play | Play policy | "types of personal and sensitive user data your app accesses, collects, uses, and shares" | 2026-12-28 | `data-collected`, `sharing` |
| What, how collected, and all uses of data | Apple | Apple 5.1.1(i) | "what data, if any, the app/service collects, how it collects that data, and all uses of that data" | 2026-12-28 | `data-collected`, `data-use` |
| How the data is used | Slack | Slack | "How the data that is collected is used." | 2026-12-28 | section `data-use` |
| How user data is collected, used and shared (Chrome) | Chrome Web Store | Chrome policy | "How your Product collects, uses and shares user data" | 2026-12-28 | `data-collected`, `data-use`, `sharing` |
| All parties data is shared with | Chrome Web Store | Chrome policy | "All parties the user data will be shared with." | 2026-12-28 | section `sharing` |
| Third parties give equal protection | Apple | Apple 5.1.1(i) | "will provide the same or equal protection of user data" | 2026-12-28 | `sharing` option |
| Secure data handling procedures | Google Play | Play policy | "Secure data handling procedures for personal and sensitive user data." | 2026-12-28 | section `security` |
| Secure handling incl. modern cryptography in transit (extensions that handle user data) | Chrome Web Store | Chrome FAQ (Q6) | "transmitting it via modern cryptography" | 2026-12-28 | `security` |
| How long data is kept | Slack | Slack | "How long data is kept." | 2026-12-28 | section `retention` |
| Retention and deletion policy | Google Play | Play policy | "data retention and deletion policy" | 2026-12-28 | `retention`, `deletion` |
| Retention and deletion policy; how to revoke consent and request deletion | Apple | Apple 5.1.1(i) | "Explain its data retention/deletion policies and describe how a user can revoke consent and/or request deletion" | 2026-12-28 | `retention`, `deletion` (withdraw consent option) |
| Retained data must be disclosed | Google Play | Play policy (Account Deletion) | "clearly inform users about your data retention practices" | 2026-12-28 | `retention` option "kept longer for ..." |
| How to request access, transfer or deletion | Slack | Slack | "How an individual can request to access, transfer, or delete their data" | 2026-12-28 | section `deletion` (how, identify, how long) |
| Deletion wording may be general or law-specific | Slack | Slack | "a generalized statement regarding how someone can request deletion" | 2026-12-28 | `deletion`; `regional` options |
| Contact for data requests | Slack | Slack | "Information on how to contact the service for making a request related to their data." | 2026-12-28 | `deletion` (how to make a request) |
| Deletion right for all users who can access the app | Meta | Meta terms (section 4b) | "how Users may request deletion of that data" | 2026-12-28 | `deletion` |
| Data deletion URL, may be a section of the policy | Meta | Meta settings | "This URL may be the relevant section in the application's Privacy Policy." | 2026-12-28 | `deletion` (use its anchor #deletion as the URL) |
| Account deletion in app and on the web, delete all data (apps with accounts) | Google Play | Play policy | "from within your app and outside of your app" | 2026-12-28 | `deletion` option "delete your account" |
| Data safety form asks whether users can request deletion | Google Play | Play Data safety | "Does your app provide a way for users to request deletion of their data?" | 2026-12-28 | `deletion` (keep consistent with the form) |
| Policy must match the Data safety form and be kept current | Google Play | Play policy | "the section must be consistent with the disclosures made in the app's privacy policy" and "Update regularly information in your app's Data safety section and your privacy policy" | 2026-12-28 | `changes`; hints; README |
| Policy accurate and up to date | Chrome Web Store | Chrome policy | "accurate and up to date privacy policy" | 2026-12-28 | `changes` (date of this version, how changes are announced), `updated` |
| Limited Use disclosure on homepage or one click away | Chrome Web Store | Chrome FAQ (Q1) | "must show a Limited Use disclosure" | 2026-12-28 | section `extension` |
| Privacy policy required even when no personal data is handled | Google Play | Play policy | "Apps that do not access any personal and sensitive user data must still submit a privacy policy." | 2026-12-28 | Page works with "no data" options in `data-collected` |
| Link in the store listing and inside the app | Google Play / Apple | Play policy; Apple 5.1.1(i) | "a privacy policy link or text within the app itself"; "within the app in an easily accessible manner" | 2026-12-28 | Not a page field: builder links the URL in the app (README, hints) |
| Children: policy for apps in Kids Category or collecting personal data from minors | Apple | Apple 1.3 / 5.1.4 | "must include a privacy policy and must comply with all applicable children's privacy statutes" | 2026-12-28 | section `children` |
| Children: Families policy for apps aimed at children | Google Play | Play policy; Play Data safety | "Apps that have children as a target audience must follow Google Play's" Families policy | 2026-12-28 | section `children` |
| GDPR / CCPA wording | Slack | Slack | "language specific to applicable privacy law e.g GDPR/CCPA" (optional wording, not required) | 2026-12-28 | section `regional` (optional) |

## Support page (t28)

| Required item | Store | Source URL | Quoted phrase | Checked on | Template field |
|---|---|---|---|---|---|
| Clear way to get in touch (email address or contact form) | Slack | Slack | "a clear way to get in touch with your support" | 2026-12-28 | section `contact` (email, form) |
| No extra account needed | Slack | Slack | "doesn't require signing up for any additional accounts" | 2026-12-28 | section `contact` (other channels are optional extras) |
| Response within 2 business days | Slack | Slack | "a response within 2 business days" | 2026-12-28 | section `response-time` (blank on purpose; the builder commits only to what they can keep) |
| Publicly accessible, not behind a login | Slack | Slack | "publicly accessible i.e. not behind a login" | 2026-12-28 | Static page |
| Support links must not be broken | Slack | Slack | "the support page or privacy policy links for the app are broken" (listed as a reason for concern) | 2026-12-28 | section `privacy-link` and landing links |
| Easy way to contact in the app and its Support URL | Apple | Apple 1.5 | "Make sure your app and its Support URL include an easy way to contact you" | 2026-12-28 | section `contact` |
| FAQ, how to report a bug, link to privacy policy | none | none found | Not required by any fetched store page; included as common practice | 2026-12-28 | sections `faq`, `report-bug`, `privacy-link` |

## App landing page (t29)

| Required item | Store | Source URL | Quoted phrase | Checked on | Template field |
|---|---|---|---|---|---|
| Overview of the app and problem it solves | Slack | Slack | "A clear overview of your Slack app" | 2026-12-28 | `heading`, `intro`, section `about` |
| Explanation of how it works, screenshots or GIFs | Slack | Slack | "Screenshots and GIFs are a good way" (a suggestion) | 2026-12-28 | sections `how-it-works`, `screenshots` |
| Clear path to installing | Slack | Slack | "A clear path to installing your Slack app" | 2026-12-28 | section `get-it` (plain text links, one per store) |
| Clear link to the privacy policy | Slack | Slack | "A clear link to your privacy policy." | 2026-12-28 | section `privacy-support` |
| Real web page, not a PDF, document or repository link | Slack | Slack | "not a link to a PDF, document or code repository" | 2026-12-28 | Static HTML page |
| Publicly accessible | Slack | Slack | "publicly accessible (i.e. not behind a login)" | 2026-12-28 | Static page |
| Disclaimer if the app uses an LLM | Slack | Slack | "potential to generate inaccurate responses" | 2026-12-28 | section `about` option (keep or delete) |
| Clearly communicate what each optional scope unlocks | Slack | Slack | "what functionality is unlocked by each optional scope" | 2026-12-28 | Not a template field; add to `about` if you use optional scopes |

## Not verified, left out

- Slack: the older page https://api.slack.com/start/distributing/directory (cited in ideas.md round 16) was not used; the current docs.slack.dev page above carries the same landing, support and privacy rules. The guessed URL .../security-guidelines-for-slack-marketplace-apps/ returned 404, so no Slack security item is included.
- Meta: the guessed pages /docs/development/release/data-deletion-callback/ and /docs/development/release/app-review returned 404, and the release page itself (redirected to /documentation/development/release) shows only a navigation list in text. Meta items come from the Platform Terms and the Basic Settings page only. The deletion-callback variant needs a server and is not covered.
- Meta "Terms of Service URL is required to switch to Live mode": the Basic Settings page says so for the Terms of Service URL; the Privacy Policy URL paragraph there states no such rule. No terms-of-service template is offered.
- Google Play Data safety form fields (collection, sharing, security practices, deletion request mechanism) were read, but the form itself is not a page to host; the template only keeps the policy consistent with it.
- Children's statement: none of the Slack, Play-policy, Chrome pages require a children's statement for every app. Apple and Google Play tie child rules to the Kids Category, minors' data or the Families policy. The `children` section is therefore a deliberate choice, not a universal requirement.
- GDPR/CCPA: only Slack mentions them (as optional wording) and Apple/Play name GDPR for legal-basis processing. No store page was found that lists specific GDPR or CCPA notice items, so none were added beyond the optional `regional` section.
- Chrome requirement to host the policy at a particular domain: none stated. Google OAuth production verification (domain ownership) was not checked here.
- Apple's privacy "nutrition labels" in App Store Connect and Apple's Support URL hosting rules were not fetched beyond the guideline text above.
- Whether any store accepts a shared apex such as NAME.agentsites.org as the policy host: no ownership rule found on the pages above; not tested by submitting an app.
