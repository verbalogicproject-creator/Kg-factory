#!/bin/bash
# Comprehensive Backend Test Suite
# ─────────────────────────────────────────────────────────────────────────
# Stage 11 — runs the pytest suite FIRST (139 tests; covers the full
# SAG surface incl. directives, snapshot, runtime config, manager unit
# tests) and ONLY proceeds to the legacy curl tests if pytest passes.
#
# The curl tests below are kept for now because they're a useful smoke
# test against a *running* backend (pytest uses TestClient which doesn't
# exercise the network layer). Eventually the curl block can be retired.
# ─────────────────────────────────────────────────────────────────────────

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo ""
echo "═══════════════════════════════════════════════════════════════"
echo " Stage 11 — pytest suite (primary)"
echo "═══════════════════════════════════════════════════════════════"
cd "$SCRIPT_DIR"
python3 -m pytest backend/tests -q || {
    echo ""
    echo "❌ pytest failed — fix unit/integration tests before running"
    echo "   the curl smoke tests against a live backend."
    exit 1
}
echo "✅ pytest suite green"
echo ""

set +e
echo "═══════════════════════════════════════════════════════════════"
echo " Curl smoke tests (against running backend on $API_BASE)"
echo "═══════════════════════════════════════════════════════════════"

API_BASE="http://127.0.0.1:8000/api"
PASSED=0
FAILED=0

print_test() {
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "TEST: $1"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
}

pass() {
    echo "✅ PASS: $1"
    ((PASSED++))
}

fail() {
    echo "❌ FAIL: $1"
    ((FAILED++))
}

# Test 1: Health Check
print_test "Health Check Endpoint"
response=$(curl -s "$API_BASE/health")
if echo "$response" | grep -q "healthy"; then
    pass "Health endpoint returns healthy status"
    echo "$response" | python3 -m json.tool
else
    fail "Health endpoint failed"
fi

# Test 2: Get Nodes (basic)
print_test "Get Nodes - Basic Query"
response=$(curl -s "$API_BASE/nodes?limit=5")
if echo "$response" | grep -q "total"; then
    pass "Nodes endpoint returns data"
    total=$(echo "$response" | python3 -c "import sys, json; print(json.load(sys.stdin)['total'])")
    echo "   Total nodes: $total"
    if [ "$total" -eq 71 ]; then
        pass "Correct node count (71)"
    else
        fail "Expected 71 nodes, got $total"
    fi
else
    fail "Nodes endpoint failed"
fi

# Test 3: Get Nodes with Type Filter
print_test "Get Nodes - Type Filter"
response=$(curl -s "$API_BASE/nodes?type=feature&limit=100")
if echo "$response" | grep -q "total"; then
    pass "Type filter works"
    count=$(echo "$response" | python3 -c "import sys, json; print(len(json.load(sys.stdin)['nodes']))")
    echo "   Feature nodes: $count"
else
    fail "Type filter failed"
fi

# Test 4: Get Single Node
print_test "Get Single Node by ID"
response=$(curl -s "$API_BASE/nodes/feat_custom_commands")
if echo "$response" | grep -q "Custom Commands"; then
    pass "Single node retrieval works"
    echo "   Node: $(echo "$response" | python3 -c "import sys, json; print(json.load(sys.stdin)['name'])")"
else
    fail "Single node retrieval failed"
fi

# Test 5: Get Node Relationships
print_test "Get Node Relationships"
response=$(curl -s "$API_BASE/nodes/feat_custom_commands/relationships")
if echo "$response" | grep -q "outgoing"; then
    pass "Relationships endpoint works"
    outgoing=$(echo "$response" | python3 -c "import sys, json; print(len(json.load(sys.stdin)['outgoing']))")
    incoming=$(echo "$response" | python3 -c "import sys, json; print(len(json.load(sys.stdin)['incoming']))")
    echo "   Outgoing: $outgoing, Incoming: $incoming"
else
    fail "Relationships endpoint failed"
fi

# Test 6: Get Edges
print_test "Get Edges - Basic Query"
response=$(curl -s "$API_BASE/edges?limit=10")
if echo "$response" | grep -q "total"; then
    pass "Edges endpoint returns data"
    total=$(echo "$response" | python3 -c "import sys, json; print(json.load(sys.stdin)['total'])")
    echo "   Total edges: $total"
    if [ "$total" -eq 199 ]; then
        pass "Correct edge count (199)"
    else
        fail "Expected 199 edges, got $total"
    fi
else
    fail "Edges endpoint failed"
fi

# Test 7: Get Edges with Type Filter
print_test "Get Edges - Type Filter"
response=$(curl -s "$API_BASE/edges?type=enables&limit=100")
if echo "$response" | grep -q "total"; then
    pass "Edge type filter works"
    count=$(echo "$response" | python3 -c "import sys, json; print(len(json.load(sys.stdin)['edges']))")
    echo "   'Enables' edges: $count"
else
    fail "Edge type filter failed"
fi

# Test 8: Get Single Edge
print_test "Get Single Edge by ID"
response=$(curl -s "$API_BASE/edges/e1")
if echo "$response" | grep -q "from_node"; then
    pass "Single edge retrieval works"
    from_node=$(echo "$response" | python3 -c "import sys, json; print(json.load(sys.stdin)['from_node'])")
    to_node=$(echo "$response" | python3 -c "import sys, json; print(json.load(sys.stdin)['to_node'])")
    echo "   Edge: $from_node → $to_node"
else
    fail "Single edge retrieval failed"
fi

# Test 9: Search Nodes
print_test "Search Nodes - Text Query"
response=$(curl -s -X POST "$API_BASE/search" \
    -H "Content-Type: application/json" \
    -d '{"query": "MCP", "limit": 10}')
if echo "$response" | grep -q "total"; then
    pass "Search endpoint works"
    total=$(echo "$response" | python3 -c "import sys, json; print(json.load(sys.stdin)['total'])")
    echo "   Results for 'MCP': $total"
else
    fail "Search endpoint failed"
fi

# Test 10: Get Stats
print_test "Get Graph Statistics"
response=$(curl -s "$API_BASE/stats")
if echo "$response" | grep -q "most_connected"; then
    pass "Stats endpoint works"
    echo "   Node types: $(echo "$response" | python3 -c "import sys, json; print(len(json.load(sys.stdin)['nodes']['by_type']))")"
    echo "   Edge types: $(echo "$response" | python3 -c "import sys, json; print(len(json.load(sys.stdin)['edges']['by_type']))")"
else
    fail "Stats endpoint failed"
fi

# Test 11: SQL Query (SELECT only)
print_test "SQL Query Interface - SELECT"
response=$(curl -s -X POST "$API_BASE/query" \
    -H "Content-Type: application/json" \
    -d '{"sql": "SELECT name, type FROM nodes WHERE complexity = '\''expert'\'' LIMIT 3", "params": []}')
if echo "$response" | grep -q "row_count"; then
    pass "SQL query works"
    rows=$(echo "$response" | python3 -c "import sys, json; print(json.load(sys.stdin)['row_count'])")
    echo "   Expert nodes: $rows"
else
    fail "SQL query failed"
fi

# Test 12: SQL Query Security (prevent non-SELECT)
print_test "SQL Query Security - Prevent DELETE"
response=$(curl -s -X POST "$API_BASE/query" \
    -H "Content-Type: application/json" \
    -d '{"sql": "DELETE FROM nodes WHERE id = '\''fake'\'';", "params": []}')
if echo "$response" | grep -q "Only SELECT"; then
    pass "SQL security works - blocked DELETE"
else
    fail "SQL security failed - should block non-SELECT queries"
fi

# Test 13: Collaboration - Get Context
print_test "Collaboration - Get Context"
response=$(curl -s "$API_BASE/context")
if echo "$response" | grep -q "active_node"; then
    pass "Context endpoint works"
    echo "   Active node: $(echo "$response" | python3 -c "import sys, json; print(json.load(sys.stdin)['active_node'] or 'None')")"
else
    fail "Context endpoint failed"
fi

# Test 14: Collaboration - Update Context
print_test "Collaboration - Update Context"
response=$(curl -s -X POST "$API_BASE/context" \
    -H "Content-Type: application/json" \
    -d '{"active_node": "feat_custom_commands", "selected_nodes": ["feat_custom_commands"], "view_mode": "graph"}')
if echo "$response" | grep -q "feat_custom_commands"; then
    pass "Context update works"
    echo "   Set active node: feat_custom_commands"
else
    fail "Context update failed"
fi

# Test 15: Collaboration - Send Chat Message (User)
print_test "Collaboration - User Chat Message"
response=$(curl -s -X POST "$API_BASE/chat" \
    -H "Content-Type: application/json" \
    -d '{"message": "Test message from user", "context": {"active_node": "feat_custom_commands"}}')
if echo "$response" | grep -q "message_id"; then
    pass "User chat message works"
    msg_id=$(echo "$response" | python3 -c "import sys, json; print(json.load(sys.stdin)['message_id'])")
    echo "   Message ID: $msg_id"
else
    fail "User chat message failed"
fi

# Test 16: Collaboration - Send Chat Message (Claude)
print_test "Collaboration - Claude Chat Message"
response=$(curl -s -X POST "$API_BASE/chat/claude" \
    -H "Content-Type: application/json" \
    -d '{"message": "Test response from Claude", "highlight_nodes": ["feat_custom_commands"], "action_required": false}')
if echo "$response" | grep -q "message_id"; then
    pass "Claude chat message works"
    msg_id=$(echo "$response" | python3 -c "import sys, json; print(json.load(sys.stdin)['message_id'])")
    echo "   Message ID: $msg_id"
else
    fail "Claude chat message failed"
fi

# Test 17: Collaboration - Get Messages
print_test "Collaboration - Get Recent Messages"
response=$(curl -s "$API_BASE/messages?limit=10")
if echo "$response" | grep -q "messages"; then
    pass "Get messages works"
    count=$(echo "$response" | python3 -c "import sys, json; print(len(json.load(sys.stdin)['messages']))")
    echo "   Message count: $count"
else
    fail "Get messages failed"
fi

# Test 18: Command Execution - Update Node
print_test "Command Execution - Update Node"
response=$(curl -s -X POST "$API_BASE/command" \
    -H "Content-Type: application/json" \
    -d '{"command_type": "update_node", "node_id": "feat_custom_commands", "updates": {"test_field": "test_value"}, "reason": "Test update"}')
if echo "$response" | grep -q "success"; then
    pass "Update node command works"
    success=$(echo "$response" | python3 -c "import sys, json; print(json.load(sys.stdin)['success'])")
    echo "   Success: $success"
else
    fail "Update node command failed"
fi

# Test 19: Error Handling - 404 Node
print_test "Error Handling - Non-existent Node"
response=$(curl -s "$API_BASE/nodes/nonexistent_node_12345")
if echo "$response" | grep -q "not found"; then
    pass "404 handling works correctly"
else
    fail "404 handling failed"
fi

# Test 20: Error Handling - 404 Edge
print_test "Error Handling - Non-existent Edge"
response=$(curl -s "$API_BASE/edges/nonexistent_edge_12345")
if echo "$response" | grep -q "not found"; then
    pass "Edge 404 handling works correctly"
else
    fail "Edge 404 handling failed"
fi

# Summary
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "TEST SUMMARY"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ Passed: $PASSED"
echo "❌ Failed: $FAILED"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

if [ $FAILED -eq 0 ]; then
    echo "🎉 ALL TESTS PASSED!"
    exit 0
else
    echo "⚠️  SOME TESTS FAILED"
    exit 1
fi
