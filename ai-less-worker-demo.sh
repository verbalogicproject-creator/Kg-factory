#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────
# AI-less Agent Worker — first dogfood of the intelligence-neutral pattern
# ─────────────────────────────────────────────────────────────────────────
# This script is a complete agent. No LLM in the loop. Just bash + curl +
# sleep + a registered agent key.
#
# What it proves:
#   * Every SAG capability surface (directives, chat, commands) is
#     equally reachable by a deterministic worker and by an LLM.
#   * SAG's profile + tier policy gate works identically for both.
#   * A pattern like this is the foundation of future periodic workers
#     (market ticker, doc-ingest watcher, log compactor, reconciler).
#
# Pre-conditions (already true for Checkpoint C):
#   * Backend running on localhost:8000
#   * SAG_AGENT_KEY exported (or backend/.sag-bootstrap-key readable)
#   * Tier 4 unblocked (POST /api/agent/ui/tier-policy view_shift=auto)
#
# Use STEP_PAUSE=N to change the delay between steps (default 3s).
# ─────────────────────────────────────────────────────────────────────────

set -u
STEP_PAUSE=${STEP_PAUSE:-3}
KEY="${SAG_AGENT_KEY:-$(cat /data/data/com.termux/files/home/kg-factory-sag/backend/.sag-bootstrap-key 2>/dev/null)}"
API="${API:-http://localhost:8000}"

if [ -z "$KEY" ]; then
    echo "ERROR: SAG_AGENT_KEY not set and bootstrap key file unreadable." >&2
    exit 1
fi

H_AGENT=(-H "X-Agent-Key: $KEY" -H "Content-Type: application/json")

post_directive() {
    local body=$1
    curl -s "${H_AGENT[@]}" "$API/api/agent/ui" -d "$body" \
        | python3 -c "import sys, json; d=json.load(sys.stdin); print('  →', d.get('directive_type','?'), '|', d.get('policy','?'), '|', 'event_id='+d.get('event_id','?')[:8] if 'event_id' in d else d.get('detail',''))"
}

post_chat() {
    local msg=$1
    curl -s "${H_AGENT[@]}" "$API/api/chat/agent" \
        -d "{\"message\": \"$msg\"}" \
        | python3 -c "import sys, json; d=json.load(sys.stdin); print('  →', 'chat delivered, id='+str(d.get('message_id','?')))"
}

NODE_A=tech_test_case_generation
NODE_B=emergent_background_monitor
NODE_C=practice_background_operations

echo "═══════════════════════════════════════════════════════════════════"
echo " AI-less Worker — 8-step sequence, ${STEP_PAUSE}s between"
echo "═══════════════════════════════════════════════════════════════════"

echo
echo "[1/8] switch_task_tab → graph (so highlights are visible on canvas)"
post_directive '{"directive_type":"switch_task_tab","params":{"tab":"graph"}}'
sleep "$STEP_PAUSE"

echo
echo "[2/8] highlight node A — $NODE_A"
post_directive "{\"directive_type\":\"select_nodes\",\"params\":{\"node_ids\":[\"$NODE_A\"]}}"
sleep "$STEP_PAUSE"

echo
echo "[3/8] highlight node A+B — adds $NODE_B"
post_directive "{\"directive_type\":\"select_nodes\",\"params\":{\"node_ids\":[\"$NODE_A\",\"$NODE_B\"]}}"
sleep "$STEP_PAUSE"

echo
echo "[4/8] highlight node A+B+C — adds $NODE_C"
post_directive "{\"directive_type\":\"select_nodes\",\"params\":{\"node_ids\":[\"$NODE_A\",\"$NODE_B\",\"$NODE_C\"]}}"
sleep "$STEP_PAUSE"

echo
echo "[5/8] switch_task_tab → build (moves away from canvas)"
post_directive '{"directive_type":"switch_task_tab","params":{"tab":"build"}}'
sleep "$STEP_PAUSE"

echo
echo "[6/8] scroll_page down — 1st"
post_directive '{"directive_type":"scroll_page","params":{"direction":"down"}}'
sleep "$STEP_PAUSE"

echo
echo "[7/8] scroll_page down — 2nd"
post_directive '{"directive_type":"scroll_page","params":{"direction":"down"}}'
sleep "$STEP_PAUSE"

echo
echo "[8/8] post chat message — 'AI-less worker: test complete'"
post_chat "AI-less worker: test complete"

echo
echo "═══════════════════════════════════════════════════════════════════"
echo " Sequence done. State:"
curl -s "$API/api/agent/ui/state" | python3 -m json.tool
echo "═══════════════════════════════════════════════════════════════════"
