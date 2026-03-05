"""Web search tool for the travel agent (flight prices, Indian travel sites, etc.)."""

from langchain_core.tools import tool

try:
    from duckduckgo_search import DDGS
except ImportError:
    DDGS = None


def _run_ddgs_query(ddgs, query: str, max_results: int = 6, region: str = "wt-wt") -> list:
    """Run a single DDGS text query. Returns list of result dicts."""
    return ddgs.text(query, region=region, max_results=max_results)


@tool
def web_search(query: str, max_results: int = 6) -> str:
    """Search the web for current information. Use this when the user asks for flight
    prices, hotel deals, or to compare options across Indian travel sites (e.g. MakeMyTrip,
    Goibibo, EaseMyTrip, Yatra). Include relevant keywords like destination, dates, and
    site names in the query for better results.
    """
    if DDGS is None:
        return (
            "Web search is not available. Install with: pip install duckduckgo-search"
        )
    try:
        with DDGS() as ddgs:
            results = _run_ddgs_query(ddgs, query, max_results, region="in-en")
            if not results:
                results = _run_ddgs_query(ddgs, query, max_results, region="wt-wt")
        if not results:
            return "No results found. Try a different or more specific query."
        parts = []
        for i, r in enumerate(results, 1):
            title = r.get("title", "")
            body = r.get("body", "")
            href = r.get("href", "")
            parts.append(f"{i}. **{title}**\n   {body}\n   Source: {href}")
        return "\n\n".join(parts)
    except Exception as e:
        return f"Search failed: {e}"
