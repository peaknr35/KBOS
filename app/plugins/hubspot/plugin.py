"""HubSpot plugin: CRM v3 API with a private-app token (HUBSPOT_TOKEN in .env)."""

API = "https://api.hubapi.com"


def _h(env):
    return {"Authorization": f"Bearer {env['HUBSPOT_TOKEN']}"}


async def search_contacts(args, env, http):
    body = {"query": args["query"], "limit": 10, "properties": ["firstname", "lastname", "email", "company"]}
    r = await http.post(f"{API}/crm/v3/objects/contacts/search", json=body, headers=_h(env))   # a search: reads only
    r.raise_for_status()
    rows = r.json().get("results", [])
    return {"summary": f"{len(rows)} contacts", "content": "\n".join(
        "- {firstname} {lastname} <{email}> {company}".format(**{k: (c["properties"].get(k) or "") for k in ("firstname", "lastname", "email", "company")})
        for c in rows)}


async def list_deals(args, env, http):
    r = await http.get(f"{API}/crm/v3/objects/deals", params={"limit": int(args.get("limit") or 10),
                                                            "properties": "dealname,dealstage,amount,closedate"}, headers=_h(env))
    r.raise_for_status()
    rows = r.json().get("results", [])
    return {"summary": f"{len(rows)} deals", "content": "\n".join(
        f"- {d['properties'].get('dealname')} · {d['properties'].get('dealstage')} · {d['properties'].get('amount') or '—'} · "
        f"closes {d['properties'].get('closedate') or '—'}" for d in rows)}


async def create_contact(args, env, http):
    props = {k: args[k] for k in ("email", "firstname", "lastname", "company") if args.get(k)}
    r = await http.post(f"{API}/crm/v3/objects/contacts", json={"properties": props}, headers=_h(env))
    r.raise_for_status()
    return {"summary": f"Created contact {props.get('email')}", "content": f"id {r.json().get('id')}"}
