"""Web Research tool — free web search (DuckDuckGo) + page fetch."""
import urllib.request

from core import audit

SEARCH_URL = "https://html.duckduckgo.com/html/?q={q}"


def search(query: str, max_results: int = 5) -> dict:
    audit.log(f"web.search called: {query}")
    results = []
    try:
        from duckduckgo_search import DDGS
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append({"title": r.get("title", ""), "url": r.get("href", ""),
                                "snippet": r.get("body", "")})
        source = "duckduckgo"
    except Exception:
        source = "fallback"
        results = _fallback_search(query, max_results)
    audit.log(f"web.search returned {len(results)} results ({source})")
    return {"results": results, "source": source, "query": query}


def _fallback_search(query: str, max_results: int) -> list[dict]:
    """Free HTML search via DuckDuckGo lite endpoint (no package needed)."""
    try:
        url = SEARCH_URL.format(q=urllib.parse.quote(query))
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            html = r.read().decode("utf-8", errors="ignore")
        import re
        items = []
        for m in re.finditer(r'<a[^>]*href="([^"]*uddg=[^"]*)"[^>]*>(.*?)</a>', html, re.S):
            href, title = m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()
            if href and title:
                items.append({"title": title, "url": href})
            if len(items) >= max_results:
                break
        return items
    except Exception as e:
        audit.log(f"web.search fallback failed: {e}", "warn")
        return [{"title": f"No live web results for: {query}",
                 "url": "https://duckduckgo.com/?q=" + urllib.parse.quote(query),
                 "snippet": "Web search is offline. Try the built-in knowledge base instead."}]


def fetch(url: str, max_chars: int = 4000) -> dict:
    audit.log(f"web.fetch called: {url}")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            html = r.read().decode("utf-8", errors="ignore")
        import re
        text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        audit.log(f"web.fetch ok ({len(text)} chars)")
        return {"url": url, "content": text[:max_chars]}
    except Exception as e:
        audit.log(f"web.fetch failed: {e}", "error")
        return {"url": url, "error": str(e), "content": ""}
