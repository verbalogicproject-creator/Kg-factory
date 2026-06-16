// modules/agentic-studio — public barrel.
// Stage 5 (in progress) — scaffold + sag-adapter shipped; canvas + file
// picker + studio root land in commits 4-6. See agentic-studio.md
// §"Stage 5 commit plan" for the sequence.

// SAG adapter — commit 3
export {
  AgenticStudioEmitter,
  bootstrapAgenticStudio,
  STUDIO_ID as AGENTIC_STUDIO_STUDIO_ID,
  STUDIO_NAMESPACE as AGENTIC_STUDIO_STUDIO_NAMESPACE,
  STUDIO_DISPLAY_NAME as AGENTIC_STUDIO_STUDIO_DISPLAY_NAME,
  AGENTIC_STUDIO_KINDS,
  manifest as agenticStudioManifest,
} from "./sag-adapter"
export type {
  SagClient,
  SagEmitOptions,
  SagEmittedEvent,
  BootstrapResult,
  AgenticStudioKind,
} from "./sag-adapter"

// Studio root — commit 5
export { AgenticStudio } from "./studio"
export type { AgenticStudioProps } from "./studio"

// Canvas + API re-exports for consumers who want subcomponents
export { WorkflowCanvas } from "./canvas/WorkflowCanvas"
export type { WorkflowCanvasProps } from "./canvas/WorkflowCanvas"
export { listWorkflows, getWorkflowGraph } from "./api"
export type {
  WorkflowItem,
  WorkflowListPayload,
  WorkflowNode,
  WorkflowEdge,
  WorkflowGraphPayload,
  EdgeType,
  RoutingMode,
} from "./api/types"
