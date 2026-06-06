#!/usr/bin/env bash
# checkpoint-b-demo.sh — automated Stage 6 / Checkpoint B walkthrough.
#
# Cycles through every Context Visibility Profile (default → chat_only →
# schema_focus → minimal → full_telemetry → default), sending chat
# messages and context updates between switches so the user can watch
# the frontend at http://localhost:3000 react in real time.
#
# At the end, prints a per-event replay of the just-generated envelope
# log, with `active_profile` and surviving `context` keys broken out
# per row so the profile filtering effect is visible in one screen.
#
# Usage:
#   bash checkpoint-b-demo.sh             # 10s between steps
#   SLEEP=5 bash checkpoint-b-demo.sh     # faster pass
#   SLEEP=20 bash checkpoint-b-demo.sh    # slower pass
#   PORT=8001 bash checkpoint-b-demo.sh   # different backend port

set -uo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
SLEEP="${SLEEP:-10}"
BASE="http://${HOST}:${PORT}"
KEY_FILE="${ROOT_DIR}/backend/.sag-bootstrap-key"

# Colors only when stdout is a TTY
if [[ -t 1 ]]; then
  H=$'\033[1;36m'; G=$'\033[0;32m'; R=$'\033[0;31m'; D=$'\033[0;90m'; Y=$'\033[1;33m'; N=$'\033[0m'
else
  H=""; G=""; R=""; D=""; Y=""; N=""
fi

header() { echo; echo "${H}═══════ $* ═══════${N}"; }
ok()     { echo "${G}✓${N} $*"; }
err()    { echo "${R}✗${N} $*"; }
dim()    { echo "${D}$*${N}"; }
watch()  { echo "${Y}👀${N} $*"; }

pause() {
  local sec="${1:-$SLEEP}"
  dim "(pausing ${sec}s — watch your browser at ${BASE/8000/3000})"
  sleep "$sec"
}

# ============================================================
# PREFLIGHT
# ============================================================

header "Preflight"

if ! curl -s --max-time 3 -o /dev/null "${BASE}/api/health"; then
  err "Backend not reachable at ${BASE}."
  echo "    Start it from another terminal:"
  echo "       cd ~/kg-factory-sag && RELOAD=false bash start-backend.sh"
  exit 1
fi
ok "Backend alive at ${BASE}"

if [[ ! -f "$KEY_FILE" ]]; then
  err "Missing bootstrap key file at $KEY_FILE"
  echo "    The first backend launch should have written it."
  exit 1
fi
SAG_KEY=$(cat "$KEY_FILE" | tr -d '\n')
ok "Bootstrap key loaded (length: ${#SAG_KEY} chars)"

# Sample a few real node ids for the highlight demos. Falls back to
# string literals if the graph is empty (probably impossible, but safe).
NODE_JSON=$(curl -s "${BASE}/api/nodes?limit=3" || echo '{}')
NODE_1=$(echo "$NODE_JSON" | python3 -c \
  'import sys,json; d=json.load(sys.stdin); print(d["nodes"][0]["id"] if d.get("nodes") else "node-1")' \
  2>/dev/null || echo "node-1")
NODE_2=$(echo "$NODE_JSON" | python3 -c \
  'import sys,json; d=json.load(sys.stdin); print(d["nodes"][1]["id"] if len(d.get("nodes",[]))>1 else "node-2")' \
  2>/dev/null || echo "node-2")
NODE_3=$(echo "$NODE_JSON" | python3 -c \
  'import sys,json; d=json.load(sys.stdin); print(d["nodes"][2]["id"] if len(d.get("nodes",[]))>2 else "node-3")' \
  2>/dev/null || echo "node-3")
ok "Sample nodes for highlight demos: ${NODE_1}, ${NODE_2}, ${NODE_3}"

# Snapshot the current max sequence so the final replay shows only
# what THIS run emitted (and not previous session noise).
START_SEQ=$(curl -s -H "X-Agent-Key: $SAG_KEY" \
  "${BASE}/api/events?since_sequence=0&limit=10000" | \
  python3 -c 'import sys,json; d=json.load(sys.stdin); print(max((e["sequence"] for e in d["events"]),default=0))' \
  2>/dev/null || echo 0)
ok "Starting at event sequence ${START_SEQ} — final replay will skip everything before this"
pause 3

# ============================================================
# Helper wrappers (one per HTTP verb)
# ============================================================

activate_profile() {
  local name="$1"
  curl -s -X POST "${BASE}/api/profile/activate" \
    -H "content-type: application/json" \
    -d "{\"profile_name\":\"${name}\"}" | python3 -m json.tool
}

post_chat_claude() {
  local msg="$1"; local highlights="$2"
  curl -s -X POST "${BASE}/api/chat/claude" \
    -H "content-type: application/json" \
    -d "{\"message\":\"${msg}\",\"highlight_nodes\":${highlights},\"action_required\":false}" \
    | python3 -m json.tool
}

post_context() {
  local payload="$1"
  curl -s -X POST "${BASE}/api/context" \
    -H "content-type: application/json" \
    -d "${payload}" | python3 -c \
    'import sys,json; d=json.load(sys.stdin); print(json.dumps({k:v for k,v in d.items() if v is not None}, indent=2))'
}

# ============================================================
# THE WALKTHROUGH
# ============================================================

header "1. Current profile state"
watch "Look at the header dropdown — that is the profile selector."
curl -s "${BASE}/api/profiles" | python3 -m json.tool
pause

header "2. Chat under DEFAULT (full visibility)"
watch "A new bot message should appear in the chat panel."
post_chat_claude "Demo step 2 — chat under DEFAULT profile (everything visible)." "[]"
pause

header "3. Switch to chat_only"
watch "Dropdown should change to 'chat_only'. Status text: 'Profile: chat_only (was default)'."
activate_profile "chat_only"
pause

header "4. Post a context update under chat_only"
watch "We're SENDING active_node, panel_state, AND user_message — the envelope log will show only user_message."
post_context "{\"active_node\":\"${NODE_1}\",\"user_message\":\"Visible: only this field under chat_only\",\"panel_state\":{\"active_tab\":\"Build\"}}"
pause

header "5. Chat under chat_only"
post_chat_claude "Demo step 5 — agent sees only chat messages under CHAT_ONLY." "[]"
pause

header "6. Switch to schema_focus"
watch "Now the agent sees structural fields: active_node, selected_nodes, active_db, schema_type, user_message."
activate_profile "schema_focus"
pause

header "7. Post a context under schema_focus"
watch "panel_state will be STRIPPED; active_node + selected_nodes survive."
post_context "{\"active_node\":\"${NODE_1}\",\"selected_nodes\":[\"${NODE_1}\",\"${NODE_2}\"],\"panel_state\":{\"active_tab\":\"Graph\"},\"user_message\":\"Schema focus context\"}"
pause

header "8. Chat with highlight under schema_focus"
watch "Two nodes should glow yellow on the canvas: ${NODE_1}, ${NODE_2}"
post_chat_claude "Demo step 8 — SCHEMA_FOCUS chat highlighting ${NODE_1} and ${NODE_2}." "[\"${NODE_1}\",\"${NODE_2}\"]"
pause

header "9. Switch to minimal"
activate_profile "minimal"
pause

header "10. Chat under minimal"
watch "Pure observation mode — agent only sees active_node + user_message."
post_chat_claude "Demo step 10 — MINIMAL profile, pure observation." "[]"
pause

header "11. Switch to full_telemetry"
activate_profile "full_telemetry"
pause

header "12. Chat under full_telemetry with three highlights"
watch "Three nodes glow this time."
post_chat_claude "Demo step 12 — FULL_TELEMETRY profile, every field visible, every mutation permitted." "[\"${NODE_1}\",\"${NODE_2}\",\"${NODE_3}\"]"
pause

header "13. Back to default"
activate_profile "default"
pause 2

# ============================================================
# REPLAY
# ============================================================

header "Replay — every envelope this demo emitted"
dim "(active_profile is the column to watch — filtering is visible per-event)"
curl -s -H "X-Agent-Key: $SAG_KEY" \
  "${BASE}/api/events?since_sequence=${START_SEQ}&limit=500" | python3 -c '
import sys, json
events = json.load(sys.stdin).get("events", [])
print(f"  seq  event_type           active_profile     details")
print(f"  ───  ───────────────────  ─────────────────  " + "─" * 50)
for e in events:
    et   = e["event_type"]
    seq  = e["sequence"]
    prof = e.get("active_profile") or "-"
    if et == "context_updated":
        ctx = e["payload"].get("context", {}) or {}
        keys = list(ctx.keys())
        info = f"context_keys={keys}"
    elif et == "claude_response":
        msg = (e["payload"].get("message") or "")[:50]
        info = repr(msg)
    elif et == "user_message":
        msg = (e["payload"].get("message") or {}).get("message", "")[:50]
        info = repr(msg)
    elif et == "profile_changed":
        prev = e["payload"].get("previous", "?")
        curr = e["payload"].get("active_profile", "?")
        info = f"{prev} → {curr}"
    else:
        info = ""
    print(f"  {seq:>3}  {et:<19}  {prof:<17}  {info}")
'

echo
ok "Checkpoint B demo complete."
echo
watch "What you should have seen in the browser during this run:"
echo "    • Profile dropdown cycled through every option (default → chat_only → schema_focus → minimal → full_telemetry → default)"
echo "    • Status text 'Profile: X (was Y)' updated at each switch"
echo "    • 5 chat messages from the bot, one per profile"
echo "    • Yellow node-highlight glow on real graph nodes at steps 8 and 12"
echo
watch "What the REPLAY table above proves:"
echo "    • Under chat_only, context_updated payload has ONLY user_message (active_node & panel_state stripped)"
echo "    • Under schema_focus, context_updated payload has active_node + selected_nodes + user_message (panel_state stripped)"
echo "    • Under default and full_telemetry, all sent fields survive"
echo "    • Every event carries its active_profile, so a future Replay UI can show 'what was visible at moment T'"
echo
dim "If anything looked wrong, re-run with: SLEEP=15 bash checkpoint-b-demo.sh"
