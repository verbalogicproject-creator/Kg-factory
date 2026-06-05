#!/bin/bash
# Test Claude Integration Scripts
# Validates kg_context.py and kg_execute.py functionality

SCRIPT_DIR="claude_integration"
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

cd "$SCRIPT_DIR" || exit 1

# Test 1: kg_context.py - Basic execution
print_test "kg_context.py - Basic Execution"
output=$(python3 kg_context.py 2>&1)
if [ $? -eq 0 ]; then
    pass "Script executes without errors"
    if echo "$output" | grep -q "COLLABORATION CONTEXT"; then
        pass "Output formatting correct"
    else
        fail "Output formatting incorrect"
    fi
else
    fail "Script execution failed"
fi

# Test 2: kg_context.py - JSON output
print_test "kg_context.py - JSON Output"
output=$(python3 kg_context.py --json 2>&1)
if echo "$output" | python3 -m json.tool > /dev/null 2>&1; then
    pass "JSON output is valid"
else
    fail "JSON output is invalid"
fi

# Test 3: kg_context.py - Help message
print_test "kg_context.py - Help Message"
output=$(python3 kg_context.py --help 2>&1)
if echo "$output" | grep -q "usage:"; then
    pass "Help message displays correctly"
else
    fail "Help message failed"
fi

# Test 4: kg_execute.py - Help message
print_test "kg_execute.py - Help Message"
output=$(python3 kg_execute.py --help 2>&1)
if echo "$output" | grep -q "usage:"; then
    pass "Help message displays correctly"
else
    fail "Help message failed"
fi

# Test 5: kg_execute.py - Send simple message
print_test "kg_execute.py - Send Simple Message"
output=$(python3 kg_execute.py msg "Test message from script test" 2>&1)
if [ $? -eq 0 ]; then
    pass "Message sent successfully"
    if echo "$output" | grep -q "Message sent"; then
        pass "Success message displayed"
    else
        fail "Success message not displayed"
    fi
else
    fail "Message sending failed"
fi

# Test 6: kg_execute.py - Send message with highlight
print_test "kg_execute.py - Message with Node Highlighting"
output=$(python3 kg_execute.py msg "Test with highlights" \
    --highlight feat_custom_commands prim_shell_exec 2>&1)
if [ $? -eq 0 ]; then
    pass "Message with highlights sent"
    if echo "$output" | grep -q "Highlighted"; then
        pass "Highlight nodes confirmed"
    else
        fail "Highlight confirmation missing"
    fi
else
    fail "Message with highlights failed"
fi

# Test 7: kg_execute.py - Update node
print_test "kg_execute.py - Update Node Field"
output=$(python3 kg_execute.py update-node feat_custom_commands \
    --field test_script_field \
    --value '"test_value_from_script"' \
    --reason "Testing update from script" 2>&1)
if echo "$output" | grep -q "Updated node" || echo "$output" | grep -q "success"; then
    pass "Node update command executed"
else
    fail "Node update command failed"
    echo "$output"
fi

# Test 8: Verify context was set in earlier tests
print_test "Verify Context Persistence"
output=$(python3 kg_context.py --json 2>&1)
context_json=$(echo "$output" | python3 -m json.tool 2>/dev/null)
if echo "$context_json" | grep -q "active_node"; then
    pass "Context structure is correct"
else
    fail "Context structure is incorrect"
fi

# Test 9: Message retrieval through kg_context.py
print_test "kg_context.py - Message Retrieval"
output=$(python3 kg_context.py --messages 2>&1)
if [ $? -eq 0 ]; then
    pass "Messages retrieved successfully"
else
    fail "Message retrieval failed"
fi

# Test 10: Integration - Full workflow
print_test "Integration - Full Collaboration Workflow"

# Step 1: Send user message (simulated via API)
curl -s -X POST "http://localhost:8000/api/chat" \
    -H "Content-Type: application/json" \
    -d '{"message": "Claude, analyze feat_custom_commands", "context": {"active_node": "feat_custom_commands"}}' \
    > /dev/null

# Step 2: Claude reads context
output=$(python3 kg_context.py 2>&1)
if echo "$output" | grep -q "feat_custom_commands"; then
    pass "Claude can see user's active node"
else
    fail "Claude cannot see user's active node"
fi

# Step 3: Claude responds
response_output=$(python3 kg_execute.py msg "Analysis complete: Custom Commands System has 3 outgoing and 9 incoming relationships" \
    --highlight feat_custom_commands 2>&1)
if [ $? -eq 0 ]; then
    pass "Claude can send response"
else
    fail "Claude cannot send response"
fi

# Step 4: Verify message was stored
msg_check=$(curl -s "http://localhost:8000/api/messages?limit=10")
if echo "$msg_check" | grep -q "Analysis complete"; then
    pass "Message persisted in database"
else
    fail "Message not persisted"
fi

# Test 11: Error handling - Invalid node ID
print_test "Error Handling - Invalid Node ID"
output=$(python3 kg_execute.py update-node nonexistent_node_999 \
    --field test --value '"test"' 2>&1)
# Script should still exit 0 even if update fails (command executed, just failed)
if echo "$output" | grep -q "success.*False" || echo "$output" | grep -q "failed"; then
    pass "Handles invalid node ID gracefully"
else
    fail "Error handling for invalid node failed"
fi

# Test 12: Script permissions
print_test "Script Permissions - Executable"
if [ -x "kg_context.py" ]; then
    pass "kg_context.py is executable"
else
    fail "kg_context.py is not executable"
fi

if [ -x "kg_execute.py" ]; then
    pass "kg_execute.py is executable"
else
    fail "kg_execute.py is not executable"
fi

# Summary
cd ..
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "CLAUDE SCRIPTS TEST SUMMARY"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ Passed: $PASSED"
echo "❌ Failed: $FAILED"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

if [ $FAILED -eq 0 ]; then
    echo "🎉 ALL CLAUDE SCRIPT TESTS PASSED!"
    exit 0
else
    echo "⚠️  SOME TESTS FAILED"
    exit 1
fi
