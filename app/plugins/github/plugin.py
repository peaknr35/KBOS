"""GitHub plugin: REST API v3 with a personal access token (GITHUB_TOKEN in .env)."""

import base64

API = "https://api.github.com"


def _h(env):
    return {"Authorization": f"Bearer {env['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}


async def search_repos(args, env, http):
    r = await http.get(f"{API}/search/repositories", params={"q": args["query"], "per_page": int(args.get("limit") or 5)}, headers=_h(env))
    r.raise_for_status()
    items = r.json().get("items", [])
    return {"summary": f"{len(items)} repositories", "content": "\n".join(
        f"- {i['full_name']} ★{i['stargazers_count']} — {i.get('description') or ''} ({i['html_url']})" for i in items)}


async def list_issues(args, env, http):
    r = await http.get(f"{API}/repos/{args['repo']}/issues", params={"state": args.get("state") or "open", "per_page": 20}, headers=_h(env))
    r.raise_for_status()
    issues = [i for i in r.json() if "pull_request" not in i]
    return {"summary": f"{len(issues)} issues in {args['repo']}", "content": "\n".join(
        f"- #{i['number']} {i['title']} [{i['state']}] {i['html_url']}" for i in issues)}


async def read_file(args, env, http):
    params = {"ref": args["ref"]} if args.get("ref") else None
    r = await http.get(f"{API}/repos/{args['repo']}/contents/{args['path'].lstrip('/')}", params=params, headers=_h(env))
    r.raise_for_status()
    data = r.json()
    text = base64.b64decode(data.get("content", "")).decode("utf-8", errors="replace")
    return {"summary": f"Read {args['repo']}/{args['path']}", "content": text[:6000]}


async def create_issue(args, env, http):
    r = await http.post(f"{API}/repos/{args['repo']}/issues", json={"title": args["title"], "body": args.get("body", "")}, headers=_h(env))
    r.raise_for_status()
    i = r.json()
    return {"summary": f"Created issue #{i['number']}", "content": i["html_url"]}
