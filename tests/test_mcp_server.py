from __future__ import annotations

import json
import unittest
from pathlib import Path

try:
    from praman import mcp_server
except ModuleNotFoundError as exc:  # optional extra not installed
    raise unittest.SkipTest('install the MCP extra: pip install -e ".[mcp]"') from exc

ROOT = Path(__file__).resolve().parents[1]


class McpServerTests(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "samples" / "draft_with_fake_citation.md").read_text(encoding="utf-8")

    def test_verify_draft_tool(self):
        payload = json.loads(mcp_server.praman_verify_draft(self.text))
        self.assertEqual(payload["schema"], "praman.receipt.v1")
        self.assertEqual(payload["summary"]["citations"], 4)
        self.assertEqual(payload["summary"]["not_found"], 1)
        self.assertTrue(payload["integrity"]["hash"])

    def test_verify_citation_tool(self):
        payload = json.loads(
            mcp_server.praman_verify_citation(
                "2026 INSC 668",
                "The Supreme Court adopted a zero-tolerance approach to unverified AI-generated precedents.",
            )
        )
        self.assertEqual(payload["check"]["status"], "verified")
        self.assertEqual(payload["check"]["support"]["status"], "supported")

    def test_list_cases_tool(self):
        payload = json.loads(mcp_server.praman_list_cases())
        self.assertEqual(len(payload["cases"]), 3)
        self.assertIn("2026 INSC 668", payload["cases"][0]["citations"])

    def test_verify_receipt_tool_accepts_untampered_receipt(self):
        receipt = mcp_server.praman_verify_draft(self.text)
        result = json.loads(mcp_server.praman_verify_receipt(receipt))
        self.assertTrue(result["valid"])
        self.assertEqual(result["claimed_hash"], result["computed_hash"])

    def test_verify_receipt_tool_rejects_tampering(self):
        data = json.loads(mcp_server.praman_verify_draft(self.text))
        data["summary"]["verified"] = 99
        result = json.loads(mcp_server.praman_verify_receipt(json.dumps(data)))
        self.assertFalse(result["valid"])

    def test_empty_draft_is_rejected(self):
        payload = json.loads(mcp_server.praman_verify_draft("   "))
        self.assertIn("error", payload)

    def test_tools_are_registered(self):
        import asyncio

        tools = asyncio.run(mcp_server.mcp.list_tools())
        names = {tool.name for tool in tools}
        self.assertEqual(
            names,
            {
                "praman_verify_draft",
                "praman_verify_citation",
                "praman_list_cases",
                "praman_verify_receipt",
            },
        )


if __name__ == "__main__":
    unittest.main()
