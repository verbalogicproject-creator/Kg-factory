RAG and Graph-RAG.

Embedders studio for creating RAG and Graph-RAG.

Per the canonical-substrate plan (Atlas Stage 4): visualizes existing
`rag-projects/proj_*/` bundles as graphs on a node-studio-style canvas.
Reads project KG extraction (`proj_*/kg/run_<id>.extraction.json`) and
renders entities as nodes + relations as edges.

Read-only viz in Stage 4. Future stages add: live editing of the KG,
export-as-node (consumable by other studios per main-concept.md), live
re-extraction triggers.

See start-here.md for routing, rag-graph-pipeline.ctx for cluster
topology, rag-graph-pipeline.md for node detail.
