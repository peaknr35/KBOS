# Launch Checklist (Stage 12)

What a landing page, pricing page, and store listing need before stage 13
will deploy.

## Landing page requirements

### Content
- Tagline (≤ 10 words) matching `positioning.md`
- Subhead (≤ 20 words) stating the concrete benefit
- Three-column feature block from `parity-matrix.csv` SHIPPED features
- A "what makes this different" block drawn from `positioning.md` — does
  not name competitors in copy
- One primary CTA (sign up, download, star on GitHub)
- Footer: links to privacy, terms, support, source (if open)

### Accessibility
- WCAG AA on every color pair (contrast_check.py)
- All interactive elements keyboard-navigable
- Alt text on every image
- Skip-to-content link
- Semantic HTML (h1, h2, main, nav, footer)

### Performance
- Hero image under 100KB after compression
- No render-blocking JS
- Fonts preloaded
- Total page weight target: under 500KB

### Technical
- OG image at `/og.png` (1200x630)
- `favicon.svg` + `favicon.ico`
- `robots.txt`, `sitemap.xml`
- `<meta name="description">` under 160 chars

## Pricing page requirements

- Three tiers (free, pro, scale) unless positioning says otherwise
- Each tier: price, feature list, CTA
- Billing frequency toggle (monthly/annual) if applicable
- FAQ section covering: cancellation, refunds, team billing, enterprise
- Clear statement: no hidden fees, prorations rules

## Store/marketplace listing requirements

- Name: matches brand
- Tagline: ≤ 60 chars
- Short description: ≤ 160 chars
- Long description: 300-600 words
- Keywords: 5-10, no stuffing
- Category: specific, not "Other"
- Screenshots: minimum 3, at listing's required dimensions
- Privacy policy URL (must exist, must be reachable)
- Support URL (email or form)
- Icon: at listing's required dimensions

## Lint rules (listing_lint.py enforces)

Fail on:
- Any required field missing
- Short description > 160 chars
- Long description < 300 or > 600 words
- Fewer than 3 screenshots
- Keyword count outside 5-10
- Keyword appears more than 3 times across all fields (stuffing)
- No-go words from `_config/brand.md`
- Email in long description (use support URL instead)

Warn on:
- Tagline > 50 chars (allowed up to 60 but tight is better)
- Long description < 400 words (short is usually weak)
- Only one CTA variant

## What blocks deploy (stage 13 preflight)
- Contrast report has any AA fail
- Listing lint has any error
- OG image missing
- Privacy policy URL missing or returns non-200

What warns but does not block:
- Hero image > 100KB
- Keyword count 10 (right at edge)
- Long description near word limits
