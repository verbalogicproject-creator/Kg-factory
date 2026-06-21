---
name: gemini-stack-collection
description: Local knowledge base of 21 indexed domains (Gemini SDK, Phaser, Kubernetes, Rust, Go, FastAPI, Postgres, Mantine, Three.js, TypeScript, Tailwind, react-grid-layout, ARIA, aesthetics, React, intake, jewelry, recipes, meta-patterns/anti-patterns, etc.). 819 chunks across 197 docs. Hybrid retrieval (cosine + BM25) over local EmbeddingGemma-300m INT8 ONNX. Zero-hallucination — only returns indexed content.
graph_format: kg-factory/1.0
type: rag
graph:
  layout: dagre-LR
  nodes:
    - id: about
      type: system-prompt
      anchor: "#about"
      label: "Collection Info"
    - id: mcp
      type: tool
      tool: "mcp__gemini-stack__search_docs"
      label: "MCP Search"
    - id: getdoc
      type: tool
      tool: "mcp__gemini-stack__get_doc"
      label: "MCP Get-Doc"
    - id: retrieval
      type: workflow
      label: "Hybrid Retrieval"
    - id: budget
      type: cost-ceiling
      usd: 0.0
      scope: per-call
      label: "Free (local)"
  edges:
    - { from: about, to: retrieval, kind: configures }
    - { from: mcp, to: retrieval, kind: equips }
    - { from: getdoc, to: retrieval, kind: equips }
    - { from: budget, to: retrieval, kind: gates }
---

# Gemini-Stack Collection {#about}

A local hybrid-retrieval RAG over 21 indexed domains. Always grounded in the indexed
corpus — never invents content that isn't there.

**Retrieval:**
- Cosine similarity over EmbeddingGemma-300m INT8 ONNX embeddings (local).
- BM25 over the same chunks, blended with cosine via reciprocal rank fusion.
- Returns top-k chunks with source attribution.

**Access:**
- `mcp__gemini-stack__search_docs` — semantic search → chunk list.
- `mcp__gemini-stack__get_doc` — fetch a specific doc by id.

**Cost:** zero. Local model, local corpus, local index.

**When to use:** when grounding an answer in indexed documentation, NOT general LLM knowledge.
When the corpus doesn't contain the topic, say so — do not fall back to memorized content.
