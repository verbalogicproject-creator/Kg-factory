/**
 * node-studio entry point.
 *
 * Stage 0 scaffold — re-exports the manifest now; NodeStudio component
 * lands in studio.tsx (C7) once the canvas, nodes, edges, and sag-adapter
 * pieces (C2–C6) are in place.
 */

export {
  manifest,
  NODE_STUDIO_KINDS,
  STUDIO_ID,
  STUDIO_NAMESPACE,
  STUDIO_DISPLAY_NAME,
} from './manifest';
export type { NodeStudioKind } from './manifest';
export { bootstrap } from './bootstrap';
export type { BootstrapSummary } from './bootstrap';
export type { SagClient, SagEmitOptions, SagEmittedEvent } from './sag-adapter';
export { StudioEmitter, makeDebouncedStatePusher } from './sag-adapter';
export { NodeStudio } from './studio';
export type { NodeStudioProps } from './studio';
