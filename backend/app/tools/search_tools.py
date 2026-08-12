"""
search_tools.py
Free custom agent tools for web search and content scraping.

Tools:
  - WebSearchTool  : DuckDuckGoSearchRun wrapper via langchain_community
  - WebScraperTool : requests + BeautifulSoup4 HTML extractor
"""

import requests
from bs4 import BeautifulSoup
from langchain_core.tools import tool
from langchain_community.tools import DuckDuckGoSearchRun

# ?? Shared DuckDuckGo search runner (instantiated once) ??????????????????????
_ddg_search = DuckDuckGoSearchRun()

# ?? Constants ?????????????????????????????????????????????????????????????????
MAX_SCRAPE_CHARS = 1500
SCRAPER_TIMEOUT  = 12   # seconds
SCRAPER_HEADERS  = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


# ?? Tool 1: Web Search ????????????????????????????????????????????????????????

@tool("WebSearchTool")
def web_search(query: str) -> str:
    """
    Search the internet for a given query using DuckDuckGo.
    Returns a concise summary of the top web results including titles,
    URLs, and snippet text. Use this to find relevant sources, statistics,
    news, and data about any market or industry topic.

    Args:
        query: The search query string (e.g. 'EV battery market size 2025 CAGR').
    """
    try:
        result = _ddg_search.run(query)
        if not result or result.strip() == "":
            return f"No results returned for query: '{query}'. Try rephrasing."
        return result
    except Exception as e:
        return (
            f"WebSearchTool failed for query '{query}': {str(e)}. "
            "Try a different search query."
        )


# ?? Tool 2: Web Scraper ???????????????????????????????????????????????????????

@tool("WebScraperTool")
def web_scraper(url: str) -> str:
    """
    Fetch and extract the clean readable text content from a given web page URL.
    Strips all HTML markup, JavaScript, CSS, navigation, and ads.
    Returns up to 4,000 characters of the main body text to stay within
    the LLM context window. Use this after WebSearchTool to read the full
    content of relevant pages.

    Args:
        url: The full URL of the web page to scrape (must start with http/https).
    """
    try:
        # Basic URL validation
        if not url.startswith(("http://", "https://")):
            return f"WebScraperTool: Invalid URL '{url}'. Must start with http:// or https://"

        response = requests.get(
            url,
            headers=SCRAPER_HEADERS,
            timeout=SCRAPER_TIMEOUT,
        )

        if response.status_code != 200:
            return (
                f"WebScraperTool: Failed to fetch '{url}'. "
                f"HTTP status code: {response.status_code}."
            )

        # Parse HTML
        soup = BeautifulSoup(response.text, "html.parser")

        # Strip noisy, non-content tags
        for tag in soup(["script", "style", "noscript", "nav",
                          "footer", "header", "aside", "form",
                          "iframe", "svg", "img", "button"]):
            tag.decompose()

        # Extract text and normalise whitespace
        raw_text = soup.get_text(separator=" ")
        cleaned  = " ".join(raw_text.split())   # collapse all whitespace to single spaces

        if not cleaned:
            return f"WebScraperTool: No readable text found at '{url}'."

        # Truncate to avoid overflowing LLM context
        truncated = cleaned[:MAX_SCRAPE_CHARS]
        suffix = " ... [content truncated]" if len(cleaned) > MAX_SCRAPE_CHARS else ""

        return f"[Source: {url}]\n\n{truncated}{suffix}"

    except requests.exceptions.Timeout:
        return (
            f"WebScraperTool: Request timed out after {SCRAPER_TIMEOUT}s "
            f"for URL '{url}'. Try a different source."
        )
    except requests.exceptions.ConnectionError:
        return f"WebScraperTool: Could not connect to '{url}'. Check the URL or network."
    except Exception as e:
        return f"WebScraperTool: Unexpected error scraping '{url}': {str(e)}."
