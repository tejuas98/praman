# Praman × Irys Stateful Swarms

Praman is designed to sit **after** a stateful swarm, not inside it.

The swarm reads the record, builds a source-grounded blackboard, and synthesizes a
draft. Praman then asks a narrower question about that draft: **does every
citation exist, is its metadata right, and does the cited case support the
sentence it is attached to?** The answer is a receipt that can go back onto the
blackboard as evidence.

This folder contains the integration in two forms: an MCP composition and an
offline bridge.

---

## Option A — MCP composition (Claude Code / Codex)

Irys ships `irys-state`, a blackboard MCP server. Praman ships `praman-mcp`, a
citation-receipt MCP server. Register both:

```bash
# Irys blackboard state
claude mcp add blackboard -- npx @iqidis/blackboard-mcp

# Praman citation receipts
pip install -e ".[mcp]"
claude mcp add praman -- praman-mcp
```

Then the workflow is:

1. `irys_start_analysis` — ingest the matter documents.
2. `irys_add_entries` — record source-grounded observations as the swarm reads.
3. `irys_synthesis_packet` — assemble the draft from blackboard state.
4. `praman_verify_draft` — pass the draft text and get a per-citation receipt.
5. `irys_add_entries` — attach the receipt as a `observation` entry, with
   `opens_questions` for every unresolved citation.
6. `praman_verify_receipt` — re-check the receipt hash after it has travelled.

The point is not that Praman replaces the blackboard. The blackboard holds the
**analysis**; Praman holds the **proof** for the part of the analysis that can
be checked mechanically: the citations.

---

## Option B — offline bridge

If the swarm writes to disk, run Praman on its output:

```bash
python integrations/irys-stateful-swarms/verify_swarm_output.py \
    results/my-task/memo.md
```

That produces three files:

```text
receipts/memo.receipt.json
receipts/memo.receipt.html
receipts/memo.blackboard-entries.json
```

The third file is a ready-to-paste argument for `irys_add_entries`:

```json
[
  {
    "type": "observation",
    "content": "Praman citation receipt pr-...: 4 citations, 3 verified, 1 not found, 1 weak support. Status: FAIL.",
    "source": {
      "document": "memo.md",
      "section": "Citations",
      "evidence": "draft sha256=...; receipt sha256=..."
    },
    "confidence": 0.75,
    "tags": ["praman", "citation-receipt", "verification"],
    "opens_questions": [
      "Resolve not found in the verification corpus for (2099) 9 SCC 481 before filing (draft: memo.md)."
    ]
  }
]
```

The script exits `1` when the receipt status is `FAIL`, so it can also be used
as a pre-filing gate in a pipeline.

---

## What this is not

- **Not a runtime dependency.** Praman does not import `irys-stateful-swarms` and
  does not require the Irys platform. The integration is protocol-level (MCP) or
  file-level (the bridge script).
- **Not a legal conclusion.** A verified citation is not a guarantee that the
  cited paragraph supports the proposition. Praman flags; a lawyer decides.
- **Not a production corpus.** The bundled corpus has three records. Point
  `--corpus` at a matter-specific set of authorities or connect the Indian Kanoon
  adapter.
