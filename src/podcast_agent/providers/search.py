import asyncio
from hashlib import sha1

import httpx
import trafilatura

from podcast_agent.schemas import Source


def _id(url: str) -> str:
    return "src_" + sha1(url.encode()).hexdigest()[:10]


class TavilySearchProvider:
    def __init__(self, api_key: str, base_url: str = "https://api.tavily.com"):
        self.api_key, self.base_url = api_key, base_url.rstrip("/")

    async def search(self, queries: list[str], limit: int) -> list[Source]:
        found: dict[str, Source] = {}
        async with httpx.AsyncClient(timeout=30) as client:
            for query in queries:
                r = await client.post(f"{self.base_url}/search", json={"api_key": self.api_key, "query": query, "max_results": limit, "include_raw_content": True})
                r.raise_for_status()
                for item in r.json().get("results", []):
                    url = item["url"]
                    found[url] = Source(id=_id(url), title=item.get("title", url), url=url, content=item.get("raw_content") or item.get("content", ""))
        return list(found.values())[:limit]

    async def extract(self, url: str) -> str:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(f"{self.base_url}/extract", json={"api_key": self.api_key, "urls": [url]})
            r.raise_for_status()
            results = r.json().get("results", [])
            return results[0].get("raw_content", "") if results else ""


class SearXNGSearchProvider:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    async def search(self, queries: list[str], limit: int) -> list[Source]:
        found: dict[str, Source] = {}
        async with httpx.AsyncClient(timeout=30) as client:
            for query in queries:
                r = await client.get(f"{self.base_url}/search", params={"q": query, "format": "json"})
                r.raise_for_status()
                for item in r.json().get("results", [])[:limit]:
                    url = item["url"]
                    content = await self.extract(url)
                    found[url] = Source(id=_id(url), title=item.get("title", url), url=url, content=content)
        return list(found.values())[:limit]

    async def extract(self, url: str) -> str:
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            html = (await client.get(url)).text
        return await asyncio.to_thread(trafilatura.extract, html, include_links=False) or ""
