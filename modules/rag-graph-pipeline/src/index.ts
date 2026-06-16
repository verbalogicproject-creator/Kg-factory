// modules/rag-graph-pipeline — public barrel.
// Stage 4 (in progress) — scaffold + sag-adapter shipped; canvas + project
// picker + studio root land in commits 4-6. See rag-graph-pipeline.md
// §"Stage 4 commit plan" for the sequence.

// SAG adapter — commit 3
export {
  RagGraphPipelineEmitter,
  bootstrapRagGraphPipeline,
  STUDIO_ID as RAG_GRAPH_PIPELINE_STUDIO_ID,
  STUDIO_NAMESPACE as RAG_GRAPH_PIPELINE_STUDIO_NAMESPACE,
  STUDIO_DISPLAY_NAME as RAG_GRAPH_PIPELINE_STUDIO_DISPLAY_NAME,
  RAG_GRAPH_PIPELINE_KINDS,
  manifest as ragGraphPipelineManifest,
} from "./sag-adapter"
export type {
  SagClient,
  SagEmitOptions,
  SagEmittedEvent,
  BootstrapResult,
  RagGraphPipelineKind,
} from "./sag-adapter"

// Stage-4 scaffold marker — remove when studio.tsx lands in commit 5.
export const RAG_GRAPH_PIPELINE_SCAFFOLD = "stage-4-sag-adapter-lifted-2026-06-16" as const
