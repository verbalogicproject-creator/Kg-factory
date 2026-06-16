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

// Studio root — commit 5
export { RagGraphPipelineStudio } from "./studio"
export type { RagGraphPipelineStudioProps } from "./studio"

// Canvas + API re-exports for consumers who want to compose subcomponents
export { GraphCanvas } from "./canvas/GraphCanvas"
export type { GraphCanvasProps } from "./canvas/GraphCanvas"
export { listProjects, getProjectGraph } from "./api"
export type {
  GraphNode,
  GraphEdge,
  GraphStats,
  ProjectGraphPayload,
  ProjectListItem,
  ProjectListPayload,
} from "./api/types"
