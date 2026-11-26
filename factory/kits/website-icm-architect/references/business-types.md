# Business-type playbook

Map an ingested client to the right-sized ICM in one look. Each archetype below gives: the **form**, the **typical page/feature set**, the **content/data model**, the **must-haves & compliance**, and the **primary CTA**. Match the intake extraction to the closest row, then trim to the smallest good structure — a client rarely needs everything listed. When a client spans two types (a restaurant that also books events; a clinic with a shop), compose forms (see forms.md).

> How to use: read the client's business from `intake/extraction.md`, find the archetype, copy its page/feature set into `pages/` or `features/`, seed the content model, and carry the must-haves into the brief's definition of done. Anything the client asked for that isn't here is still valid — this is a starting shape, not a cage.

## Quick selector

| Business | Form | Grows features when… |
|---|---|---|
| Restaurant / café / bar | Page Library (+ `_menu`) | native online ordering or reservations |
| Retail / hardware / shop | Page Library, or Feature Umbrella if e-commerce | real cart + checkout + inventory |
| Medical / hospital / clinic / dental | Page Library (+ providers/services) | patient portal, online scheduling, bill-pay |
| Church / faith / nonprofit | Page Library (+ events/sermons) | online giving, member portal |
| Professional services (law, accounting, agency) | Page Library | client portal, intake/booking |
| Home services (plumber, HVAC, contractor) | Page Library (lead-gen) | online booking / dispatch |
| Fitness / gym / salon / spa | Page Library (+ classes/services) | class booking, memberships |
| Real estate (agent/brokerage) | Page Library + Record library (listings) | IDX/MLS search, saved searches |
| School / education | Page Library + Content Bundle | LMS, portal, applications |
| SaaS / app / marketplace | Feature Umbrella | it's an app from day one |

---

## Restaurant / café / bar
- **Form:** Page Library + a `_menu/` content collection.
- **Pages:** Home · Menu · About · Order Online · Reservations (if any) · Catering · Gallery · Contact · Careers.
- **Content model:** menu = categories → items (name, description, price, dietary tags, photo); locations; hours.
- **Must-haves:** mouth-watering food photos, mobile-first, hours/address/phone one home, map, ordering handoff (DoorDash/Toast/Square) or native, menu that non-tech staff can update.
- **Primary CTA:** Order Online / See Menu / Reserve.

## Retail / hardware store / shop
- **Form:** Page Library (brochure + catalog) → **Feature Umbrella** if true e-commerce.
- **Pages / features:** Home · Products/Departments · Services (repairs, rentals, key-cutting) · About · Locations & Hours · Contact. E-commerce adds: catalog, product, cart, checkout, account, orders.
- **Content/data model:** brochure → product/department content; e-commerce → Product, Category, Inventory, Cart, Order, Customer entities.
- **Must-haves:** local SEO, "in stock near you," store hours/directions, brands carried; e-commerce → payments, tax, shipping/pickup, inventory truth.
- **Primary CTA:** Shop / Find in Store / Get Directions / Call.

## Medical / hospital / clinic / dental
- **Form:** Page Library + providers & services collections (portal/scheduling → Feature Umbrella).
- **Pages / features:** Home · Services/Specialties · Find a Provider (directory) · Locations · Patient Info/New Patients · Appointments · Insurance & Billing · About · Contact · Careers.
- **Content/data model:** Provider (name, specialty, bio, locations, accepting-new), Service/Specialty, Location, Insurance accepted. Portal adds appointments, records, bill-pay.
- **Must-haves & compliance:** **accessibility/ADA (WCAG) is non-negotiable**, privacy — never collect PHI through an unsecured form; if a portal touches health data, that's HIPAA scope (say so, don't hand-roll); clear "call 911 / emergencies" notices; accurate provider/location/hours; language access.
- **Primary CTA:** Request Appointment / Find a Provider / Patient Portal.

## Church / faith / nonprofit
- **Form:** Page Library + events & sermons/media collections (giving/members → features).
- **Pages / features:** Home · About/Beliefs · Service Times & Location · Events/Calendar · Sermons/Media · Ministries/Programs · Give/Donate · Get Involved/Volunteer · New Here · Contact.
- **Content/data model:** Event (title, date, location, recurring), Sermon/Media (title, speaker, date, audio/video), Ministry, Staff. Nonprofit: Program, Campaign, Impact stats.
- **Must-haves:** service times & location above the fold, online giving/donations (Tithe.ly/Givelist/Stripe — a real provider), sermon media embed, events calendar, "plan your visit," mobile-first, accessibility.
- **Primary CTA:** Plan a Visit / Give / Watch.

## Professional services (law, accounting, consulting, agency)
- **Form:** Page Library (client portal/booking → features).
- **Pages:** Home · Services/Practice Areas · Team/Attorneys · Case Studies/Results · About · Insights/Blog · Contact/Consultation.
- **Content/data model:** Service/Practice Area, Team member (bio, credentials), Case study/Testimonial.
- **Must-haves:** trust signals (credentials, results, testimonials), clear consultation CTA + intake form, industry compliance in copy (legal disclaimers), fast contact.
- **Primary CTA:** Book a Consultation / Contact Us.

## Home services (plumber, HVAC, electrician, landscaping, contractor)
- **Form:** Page Library, lead-gen focused (booking/dispatch → features).
- **Pages:** Home · Services · Service Area · Reviews · Gallery/Projects · Financing (if any) · Book/Estimate · Contact.
- **Content/data model:** Service, Service Area (cities/zips), Project/Gallery, Review.
- **Must-haves:** click-to-call everywhere, "24/7 emergency" if true, service-area SEO (city pages), reviews, fast quote/estimate form.
- **Primary CTA:** Call Now / Get a Free Estimate.

## Fitness / gym / salon / spa
- **Form:** Page Library + classes/services (booking/memberships → features).
- **Pages / features:** Home · Classes/Services · Pricing/Memberships · Trainers/Staff · Schedule · Book · About · Contact.
- **Content/data model:** Class/Service, Staff/Trainer, Schedule, Membership tier.
- **Must-haves:** schedule + booking (Mindbody/Vagaro/native), pricing clarity, before/after or class photos, first-visit offer.
- **Primary CTA:** Book / Start Free Trial / See Schedule.

## Real estate (agent / brokerage)
- **Form:** Page Library + **Record library** for listings.
- **Pages / features:** Home · Listings (search) · Listing detail · Buy · Sell · Neighborhoods · About/Agents · Contact.
- **Content/data model:** Listing (price, beds/baths, sqft, photos, status, address, agent) — a record library; Agent; Neighborhood. Often IDX/MLS feed.
- **Must-haves:** listing search/filter, map, lead capture on every listing, agent contact, MLS/IDX integration or manual listing entry.
- **Primary CTA:** Search Homes / Get a Home Valuation / Contact Agent.

## School / education / childcare
- **Form:** Page Library + Content Bundle (info-heavy), portal → features.
- **Pages:** Home · About · Academics/Programs · Admissions/Enroll · Calendar · Staff/Faculty · News · Contact · Parent/Student Portal.
- **Content/data model:** Program, Staff, Event/Calendar, News/Announcement.
- **Must-haves:** accessibility, calendar, admissions/enrollment forms, staff directory, announcements, mobile.
- **Primary CTA:** Enroll / Schedule a Tour / Apply.

## SaaS / web app / marketplace / portal
- **Form:** **Feature Umbrella** (it's an app — this is the DineFlow shape).
- **Features:** auth/roles, the core value features, dashboard, billing/payments, admin, notifications.
- **Data model:** a real schema (entities + relations), roles/permissions, API contracts.
- **Must-haves:** the production quality bar in [stack.md](stack.md) — real auth, real data, payments if commerce, states everywhere, deployable.
- **Primary CTA:** Sign Up / Start Free / Get a Demo.

---

## Cross-type must-haves (every site)
Mobile-first · accurate NAP (name/address/phone) with one home · fast load · basic on-page SEO (title/description/OG per page) · accessibility (contrast, alt text, keyboard) · analytics · a working primary CTA on every page · privacy policy where forms collect data. Carry the relevant ones into `00_brief/brief.md`'s definition of done.
