import os

from langchain_tavily import TavilySearch


def search_leadership(domain):
    """
    Search for publicly available company leadership information.
    Returns search results with source URLs.
    """

    if not os.getenv("TAVILY_API_KEY"):
        return []

    try:
        search_tool = TavilySearch(
            max_results=5,
            topic="general",
            search_depth="basic"
        )

        query = (
            f"Find founders, co-founders, CEO and leadership team "
            f"of {domain}. Prefer official company pages and "
            f"reliable professional sources. Include LinkedIn "
            f"profile URLs only when clearly associated with the person."
        )

        response = search_tool.invoke({
            "query": query
        })

        results = response.get("results", [])

        cleaned_results = []

        for result in results:
            cleaned_results.append({
                "title": result.get("title", ""),
                "url": result.get("url", ""),
                "content": result.get("content", "")
            })

        return cleaned_results

    except Exception as exc:
        print(f"Tavily search failed for {domain}: {exc}")
        return []