/**
 * Debounced studio-state push helper.
 *
 * The canvas changes rapidly on drag/select/edit; pushing every change to
 * /api/atlas/studio_state would flood the server. The debounce coalesces
 * a burst of changes into a single POST representing the most recent state.
 *
 * 250 ms is a deliberate trade-off: short enough that a refresh of the Atlas
 * snapshot picks up the latest canvas within one human-perceivable beat;
 * long enough to coalesce a typical drag-select gesture into one POST.
 */

import type { SagClient } from './types';

export function makeDebouncedStatePusher(
  client: SagClient,
  studio_id: string,
  session_id: string,
  waitMs = 250,
): (state_data: Record<string, unknown>) => void {
  let timer: ReturnType<typeof setTimeout> | null = null;
  let latest: Record<string, unknown> | null = null;

  return (state_data: Record<string, unknown>) => {
    latest = state_data;
    if (timer) {
      clearTimeout(timer);
    }
    timer = setTimeout(() => {
      const snapshot = latest;
      timer = null;
      latest = null;
      if (snapshot) {
        client
          .pushStudioState({ studio_id, session_id, state_data: snapshot })
          .catch((err: unknown) => {
            // Best-effort — state push is observability, not correctness.
            // The interaction itself already emitted a SAG event.
            // eslint-disable-next-line no-console
            console.warn('[node-studio] pushStudioState failed', err);
          });
      }
    }, waitMs);
  };
}
