# The launch check: before you launch something you built

Building the product is usually the easy part. `kbos launch check <folder>` looks at a project you built (with AI or
without) and goes through 49 items in four groups:

| Group | What it covers |
|---|---|
| code | authentication, sessions, CSRF, CSP and security headers, rate limiting, input validation and sanitization, error boundaries, access control, MFA, the static audit (secrets, injection, unsafe calls) |
| data | encryption at rest, a privacy policy that matches what the app collects, a real delete path, data loss |
| operations | logging, monitoring, backups and tested restores, dependency and vulnerability scanning, CI, deployment, an incident plan, a security contact, the edge firewall |
| business | cyber liability insurance, and the platform terms you depend on (most cap what they owe you at one month's fees) |

```bash
kbos launch check ./my-app                       # the report, saved in data/runs/launch_<id>/launch.md
kbos launch prompts ./my-app                     # only the gaps, each with the prompt to give your AI
kbos launch check ./my-app --answer insurance=yes --answer pentest=no   # what only you can say, saved for next time
```

**Signs, not proof.** "Rate limiting: signs in server.js:12" means a rate-limit library is used there, not that
every route is covered. The report never says "secure".

**The privacy policy against practice.** It finds what the code collects (email addresses, payment details,
analytics, phone numbers, location) and checks that the privacy policy names each one. A copied template that only
mentions cookies gets flagged, with what's missing.

**The edge.** When Cloudflare is found, the firewall item asks whether rate-limit rules (login, sign-up, password
reset), bot rules (pricing, checkout, API docs) and WAF rules (SQL injection, XSS, path traversal) are set at the
edge, so attacks are dropped before your server pays for them.

The checklist is data: `factory/config/security/launch-checklist.yaml`. Add your own items there.
