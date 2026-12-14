#!/usr/bin/env python3
"""Call the Praman MCP server over stdio, the way an agent would.

Run from the repository root with the MCP extra installed:

    pip install -e ".[mcp]"
    python examples/mcp_receipt_demo.py
"""

from __future__ import annotations

import asyncio
import json

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

DRAFT = """\
The Supreme Court has adopted a zero-tolerance approach to unverified
AI-generated precedents (Pooja Ramesh Singh v. Jammu & Kashmir Bank Ltd.,
2026 INSC 668).

The Bombay High Court has also emphasized independent verification
(Deepak v. Heart & Soul Entertainment Ltd., 2026:BHC-AS:827).

A later tribunal followed an invented authority ((2099) 9 SCC 481).
"""


async def main() -> None:
    params = StdioServerParameters(command="praman-mcp")
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("server tools:", ", ".join(tool.name for tool in tools.tools))

            result = await session.call_tool("praman_verify_draft", {"draft_text": DRAFT})
            receipt = json.loads(result.content[0].text)
            summary = receipt["summary"]
            print(
                f"draft: {summary['citations']} citations, "
                f"{summary['verified']} verified, {summary['not_found']} not found"
            )
            print(f"status: {summary['status']}")

            result = await session.call_tool(
                "praman_verify_receipt", {"receipt_json": json.dumps(receipt)}
            )
            integrity = json.loads(result.content[0].text)
            print(f"receipt integrity: {'VALID' if integrity['valid'] else 'INVALID'}")


if __name__ == "__main__":
    asyncio.run(main())
