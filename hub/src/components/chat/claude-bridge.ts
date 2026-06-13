/**
 * claude-bridge — Claude-mode message routing.
 *
 * Stage 0 minimum-viable bridge per the plan: when the active track's
 * model is Claude, sending a message triggers an export of the full
 * context as .jsonl (B5) and offers it as a downloadable file. A
 * system-shaped message is appended back to the same context so the
 * user can see "the bridge fired, here's the file ID to pick up in
 * Claude Code."
 *
 * What this does NOT do in Stage 0:
 * - Generate an LLM reply automatically. There is no in-browser path
 *   to call Claude; the legacy claude_integration/ CLI scripts handle
 *   that out-of-band, and Stage 5 (claude-bridge studio) is the slot
 *   for a real bidirectional surface.
 * - Use Claude Code's native --resume transcript format. The .jsonl
 *   shape is the minimal canonical one from B5; AC-S0-18 records as
 *   PARTIAL in CHECKPOINT-A.md with a pointer to Stage 5 if Checkpoint
 *   A/B surfaces want full resume.
 *
 * What this DOES verify for Stage 0:
 * - AC-S0-17: switching to Claude does not drop prior messages — the
 *   durable sag_context_messages table makes that mechanical, and the
 *   panel refetches on every track change.
 * - The user-message-then-bridge-fires chain is observable as a
 *   sequence of messages in the same context: user → system (bridge
 *   confirmation).
 */

import { exportContext, appendMessage, type AtlasMessage } from '../../api/atlas';

export interface ClaudeBridgeArgs {
  context_id: string;
  session_id: string;
  onAssistantReply: (msg: AtlasMessage) => void;
}

function triggerDownload(filename: string, content: string) {
  const blob = new Blob([content], { type: 'application/x-ndjson' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  // Revoke after a short tick so Safari finishes the download.
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function handleClaudeMessage(
  args: ClaudeBridgeArgs,
): Promise<void> {
  const { context_id, onAssistantReply } = args;
  let jsonl: string;
  try {
    jsonl = await exportContext(context_id, 'claude_jsonl');
  } catch (err: unknown) {
    const msg = err instanceof Error ? err.message : String(err);
    const sys = await appendMessage(context_id, {
      role: 'system',
      content: `[claude-bridge] export failed: ${msg}`,
      model_id: 'claude',
    });
    onAssistantReply(sys);
    return;
  }
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const filename = `atlas-context-${context_id.slice(0, 8)}-${stamp}.jsonl`;
  triggerDownload(filename, jsonl);

  // Append a system-role confirmation back into the track so the user
  // sees the bridge fired (and so the AC-S0-17 evidence trail — prior
  // messages preserved + bridge ran — is captured in the message log
  // for the CHECKPOINT-A.md table).
  const sys = await appendMessage(context_id, {
    role: 'system',
    content:
      `[claude-bridge] exported ${jsonl.split('\n').filter(Boolean).length} ` +
      `message(s) as ${filename}. Pick it up in Claude Code with: ` +
      `\`claude --resume\` (Stage 0 ships the canonical .jsonl shape; ` +
      `full --resume parity is Stage 5).`,
    model_id: 'claude',
  });
  onAssistantReply(sys);
}
