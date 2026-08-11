"""GitHub tool — read operations work with the public API;
create_issue requires a GITHUB_TOKEN in .env and user approval."""
import json
import urllib.request

from core import config, audit

API = "https://api.github.com"


def _get(url: str) -> dict | list:
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "personal-ai-os",
        "Authorization": f"Bearer {config.get('GITHUB_TOKEN')}"
        if config.get("GITHUB_TOKEN") else "",
    })
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())


def search_repo(query: str) -> dict:
    audit.log(f"github.search_repo called: {query}")
    try:
        data = _get(f"{API}/search/repositories?q={urllib.parse.quote(query)}&per_page=5")
        repos = [{"full_name": r["full_name"], "stars": r["stargazers_count"],
                  "description": r.get("description", "")} for r in data.get("items", [])]
        audit.log(f"github.search_repo -> {len(repos)} repos")
        return {"repos": repos}
    except Exception as e:
        audit.log(f"github.search_repo failed: {e}", "error")
        return {"error": str(e)}


def list_issues(repo: str) -> dict:
    audit.log(f"github.list_issues called: {repo}")
    repo = repo.strip().strip("/")
    if "/" not in repo:
        repo = f"{config.get('GITHUB_USER', 'octocat')}/{repo}"
    try:
        data = _get(f"{API}/repos/{repo}/issues?state=open&per_page=10")
        issues = [{"number": i["number"], "title": i["title"],
                   "url": i["html_url"]} for i in data if "pull_request" not in i]
        audit.log(f"github.list_issues -> {len(issues)} open issues")
        return {"repo": repo, "issues": issues}
    except Exception as e:
        audit.log(f"github.list_issues failed: {e}", "error")
        return {"repo": repo, "error": str(e)}


def create_issue(repo: str, title: str, body: str) -> dict:
    audit.log(f"github.create_issue called: {repo} (HIGH risk — approved)")
    if not config.get("GITHUB_TOKEN"):
        return {"error": "GITHUB_TOKEN missing in .env — add it to create issues."}
    repo = repo.strip().strip("/")
    payload = json.dumps({"title": title, "body": body}).encode()
    req = urllib.request.Request(f"{API}/repos/{repo}/issues", data=payload, method="POST",
                                 headers={"Accept": "application/vnd.github+json",
                                          "User-Agent": "personal-ai-os",
                                          "Authorization": f"Bearer {config.get('GITHUB_TOKEN')}"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode())
        audit.log(f"github.create_issue -> #{data.get('number')} created")
        return {"created": True, "number": data.get("number"), "url": data.get("html_url")}
    except Exception as e:
        audit.log(f"github.create_issue failed: {e}", "error")
        return {"error": str(e)}
