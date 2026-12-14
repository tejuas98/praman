from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request


class IndianKanoonError(RuntimeError):
    pass


class IndianKanoonClient:
    """Minimal Indian Kanoon API client.

    The API is optional. Praman's demo runs fully offline against a local
    corpus; this client is for teams that have an Indian Kanoon API token and
    want to check citations against the live database.

    Docs: https://api.indiankanoon.org/documentation/
    """

    def __init__(self, token: str | None = None, base_url: str = "https://api.indiankanoon.org"):
        self.token = token or os.environ.get("INDIAN_KANOON_API_TOKEN", "")
        self.base_url = base_url.rstrip("/")

    def search(self, query: str, page: int = 0) -> dict:
        if not self.token:
            raise IndianKanoonError(
                "Set INDIAN_KANOON_API_TOKEN to use the live Indian Kanoon adapter. "
                "The offline demo does not need a token."
            )
        params = urllib.parse.urlencode({"formInput": query, "pagenum": page})
        request = urllib.request.Request(
            f"{self.base_url}/search/?{params}",
            headers={
                "Authorization": f"Token {self.token}",
                "Accept": "application/json",
                "User-Agent": "praman/0.1",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # pragma: no cover - network path
            raise IndianKanoonError(f"Indian Kanoon request failed: {exc}") from exc

    def format_results(self, payload: dict, limit: int = 5) -> list[str]:
        lines: list[str] = []
        for doc in payload.get("docs", [])[:limit]:
            title = doc.get("title", "(untitled)")
            docid = doc.get("docid", "")
            citation = doc.get("citation", "")
            lines.append(f"{title} | docid={docid} | {citation}".strip())
        return lines
