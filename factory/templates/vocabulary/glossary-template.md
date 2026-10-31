---
glossary: <client name>
scope: client:<client name>
schema_version: 1            # the types.yaml / relations.yaml version these terms follow
---
# Glossary: <client name>

One row per term. `Official name` is what every document and AI output uses. `Synonyms` are the other words people
write (abbreviations, product names, old names); they all mean this term. `Type` comes from types.yaml.

## Approved terms
| Official name | Synonyms | Type | Definition | Broader | Related |
|---|---|---|---|---|---|
| Order Fulfilment | order processing, fulfillment | business-process | Taking a confirmed order through picking, packing and delivery | Operations | Customer Delivery |
| CRM | Salesforce, customer system | application-component | The system that holds customers, contacts and deals | | |

## Relationships
| Term | Relation | Term |
|---|---|---|
| CRM | serves | Order Fulfilment |
| Order Fulfilment | accesses | Order Record |

## Proposed (not used until approved)
| Name | Guessed type | Seen in | Sentence | Why this type |
|---|---|---|---|---|
| Returns Process | business-process | SOP-014.pdf | "The Returns Process starts when a customer calls." | ends in "Process" |
