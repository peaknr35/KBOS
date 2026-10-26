"""Shopify plugin: Admin REST API, read-only (SHOPIFY_STORE = your-store or your-store.myshopify.com, SHOPIFY_TOKEN)."""


def _base(env):
    store = env["SHOPIFY_STORE"].replace("https://", "").split(".myshopify.com")[0]
    return f"https://{store}.myshopify.com/admin/api/{env.get('SHOPIFY_API_VERSION') or '2025-07'}"


async def _get(env, http, path, limit):
    r = await http.get(f"{_base(env)}/{path}.json", params={"limit": int(limit), **({"status": "any"} if path == "orders" else {})},
                       headers={"X-Shopify-Access-Token": env["SHOPIFY_TOKEN"]})
    r.raise_for_status()
    return r.json().get(path, [])


async def recent_orders(args, env, http):
    rows = await _get(env, http, "orders", args.get("limit") or 10)
    return {"summary": f"{len(rows)} orders", "content": "\n".join(
        f"- {o['name']} · {o.get('created_at', '')[:10]} · {o.get('total_price')} {o.get('currency', '')} · "
        f"{o.get('financial_status')}/{o.get('fulfillment_status') or 'unfulfilled'}" for o in rows)}


async def products(args, env, http):
    rows = await _get(env, http, "products", args.get("limit") or 20)
    lines = []
    for p in rows:
        v = (p.get("variants") or [{}])[0]
        lines.append(f"- {p['title']} · {v.get('price')} · stock {v.get('inventory_quantity', '—')} · {p.get('status')}")
    return {"summary": f"{len(rows)} products", "content": "\n".join(lines)}


async def customers(args, env, http):
    rows = await _get(env, http, "customers", args.get("limit") or 10)
    return {"summary": f"{len(rows)} customers", "content": "\n".join(
        f"- {c.get('first_name') or ''} {c.get('last_name') or ''} · {c.get('orders_count', 0)} orders · spent {c.get('total_spent')}"
        for c in rows)}
