/**
 * sag-adapter — rag-graph-pipeline's SAG protocol surface.
 *
 * Mirrors the shape of node-studio's and aria-core's sag-adapters.
 */

export type { SagClient, SagEmitOptions, SagEmittedEvent } from "./types"

export {
  STUDIO_ID,
  STUDIO_NAMESPACE,
  STUDIO_DISPLAY_NAME,
  RAG_GRAPH_PIPELINE_KINDS,
  manifest,
} from "./manifest"
export type { RagGraphPipelineKind } from "./manifest"

export { RagGraphPipelineEmitter } from "./emitter"

export { bootstrapRagGraphPipeline } from "./bootstrap"
export type { BootstrapResult } from "./bootstrap"
