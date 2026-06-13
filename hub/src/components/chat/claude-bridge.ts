/**
 * claude-bridge — routes Claude-mode messages through context export +
 * Claude Code's resumable session. Stub now (D4); full implementation
 * in D5.
 */

import type { AtlasMessage } from '../../api/atlas';

export interface ClaudeBridgeArgs {
  context_id: string;
  session_id: string;
  onAssistantReply: (msg: AtlasMessage) => void;
}

export async function handleClaudeMessage(
  _args: ClaudeBridgeArgs,
): Promise<void> {
  // D4 stub — no-op. D5 fills in:
  //   1. export the context via /api/atlas/contexts/{id}/export
  //   2. invoke Claude via the appropriate path (POST /api/chat/claude
  //      or the existing claude_integration scripts)
  //   3. append the assistant reply via apiAppendMessage and call
  //      onAssistantReply so the UI updates.
  return;
}
