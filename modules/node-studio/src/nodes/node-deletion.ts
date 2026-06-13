/**
 * Node-deletion confirmation helper.
 *
 * Stage 0: window.confirm() before destructive action. Future iterations
 * can replace with a styled in-canvas modal — the contract is "user is
 * asked to confirm before a SAG node_removed event is recorded."
 */

export function confirmDeletion(nodeLabels: string[]): boolean {
  if (nodeLabels.length === 0) return false;
  const list = nodeLabels.map((l) => ` • ${l || '(untitled)'}`).join('\n');
  const msg =
    nodeLabels.length === 1
      ? `Delete node?\n${list}`
      : `Delete ${nodeLabels.length} nodes?\n${list}`;
  // window.confirm is blocking & sync; fine for Stage 0.
  return globalThis.confirm?.(msg) ?? false;
}
