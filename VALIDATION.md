# Validation

## What was actually run and verified

Local demo mode, on a clean virtualenv:

```
13 passed
```

| Check | Result |
|---|---|
| All Python sources compile | ✅ |
| `/health` responds | ✅ |
| Wiki store loads 21 sources, 19 concepts, 28 relationships, 4 comparisons, 5 decisions, 2 contradictions, 4 open questions, 2 processes | ✅ |
| Hybrid query returns both wiki objects and raw evidence | ✅ |
| **Trace-and-access query surfaces `con-001` and refuses to answer** | ✅ |
| Both conflicting statements returned (INS-SYN-008 + INS-SYN-012), neither selected | ✅ |
| Contested concept marked `status: contested`, confidence 0.45 | ✅ |
| `/wiki/contradictions` reports 2 total, 1 unresolved | ✅ |
| **`as_of: 2026-02-20` excludes INS-SYN-004** (H3 rule not yet in force) | ✅ |
| **`as_of: 2025-08-01` retains superseded INS-SYN-009**, marked `in_force_at_as_of` | ✅ |
| Superseded source is flagged in warnings when queried without `as_of` | ✅ |
| Alias query ("cash settlement basis") resolves to `actual-cash-value` | ✅ |
| Ingesting a synonym creates **no** duplicate concept page | ✅ |
| Obsidian exporter regenerates all 6 folders + Home + Open Questions (55 pages) | ✅ |
| Exported contested concept carries its `[!danger] Contested` callout | ✅ |
| Exported superseded source carries its `[!danger] Superseded` callout | ✅ |
| Ingestion writes to `demo_data/uploads/`, never into the curated `demo_data/raw/` | ✅ |

## Live Azure validation (2026-07-14, swedencentral)

The full stack was deployed and exercised against a real subscription:

- **`infra/main.bicep` compiles clean and deploys successfully** - 28 resources including the free Search tier, serverless Cosmos, both model deployments and all role assignments (managed identity + deployer).
- **All 21 documents seeded through the live pipeline**: real gpt-5-mini extraction (5-11 concepts per document), real embeddings, chunks indexed in Azure AI Search, 85 curated wiki objects written to Cosmos DB.
- **All three walkthroughs reproduce against the live model**: the contradiction query returned both positions with sources and dates, named the owner, and gave no answer; `as_of: 2026-02-20` excluded INS-SYN-004 and the model answered with the 20-year rule; `as_of: 2025-08-01` retrieved the superseded v1.1 and correctly answered that depreciation was *not* recoverable.
- **The Obsidian vault regenerated from Cosmos DB** (185 pages - see the fragmentation finding below).

Three findings from the live run, all now captured in the code:

1. **Embedding SKU**: `text-embedding-3-small` deploys as `GlobalStandard` (not `Standard`) in swedencentral. Fixed in the Bicep, verified against `az cognitiveservices model list`.
2. **Deployment-name router quirk**: an embedding deployment named identically to its model (`text-embedding-3-small`) got permanently stuck in the gateway router - `unknown_model` on every call, both v1 and classic routes - while an identical deployment named `embed-3-small` worked on the first call. The Bicep now uses a separate `embeddingDeploymentName` parameter.
3. **Truncated extraction JSON**: gpt-5-mini spends reasoning tokens from the same output budget, so `max_output_tokens=5000` produced JSON cut off mid-string - the classic ask-for-JSON failure mode. Fixed with a 16k budget, `reasoning: low` for extraction, JSON mode (`text.format: json_object`) and one retry. Worth knowing: the first full seed succeeded *without* JSON mode, and two later reseeds failed on different documents - prompt-only JSON is an intermittent failure, which is exactly what makes it dangerous. Strict JSON-Schema structured outputs remain the production fix.

One measured result worth knowing: live extraction produced **149 concept objects where the curated graph has 19**. Alias-only entity resolution merged some synonyms, but most machine-named concepts could not be resolved and became provisional pages - a ~7x fragmentation factor that is the concrete argument for embedding-similarity + LLM-adjudication entity resolution ("What I would build next", item 4). The curated overlay pins the canonical graph, so behaviour is unaffected.

## What remains unverified

**The demo model is not a language model.** `DemoKnowledgeModel` is deterministic keyword logic — it exists so the repo runs with no credentials at all. It enforces the contradiction rule and the temporal rule, which is what the tests assert, but the prose it emits is not a generated answer. Set `APP_MODE=azure` for that.

**Entity resolution stops at alias matching.** No embedding similarity, no LLM adjudication. It handles the four ACV synonyms in the corpus because they are declared as aliases. It will not catch a synonym nobody has declared yet — which is precisely the case a production system has to handle.

**The patch approval lifecycle is designed, not fully built.** The low-risk auto-apply path exists in the ingestion code, but there is no approval UI and no persisted `PATCH` object for the high-risk queue. This is the largest gap between the design and the code, and I would rather state it than let you find it.
