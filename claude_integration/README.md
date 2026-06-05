# Claude Integration Scripts

These scripts enable **Claude** (AI assistant) to collaborate with you through the KG Factory GUI.

## Overview

The collaboration model:
- **YOU (User)**: Explore graph visually in browser, click nodes, ask questions via chat
- **CLAUDE (AI)**: Analyze graph programmatically, execute commands, respond via terminal
- **COMMUNICATION**: Real-time bidirectional through backend API + WebSocket

## Scripts

### 1. `kg_context.py` - Read What User Is Viewing

**Purpose:** Claude uses this to see what you're currently viewing in the GUI.

**Basic Usage:**
```bash
# Quick check - what is user viewing?
python3 kg_context.py

# Get full details of active node
python3 kg_context.py --node-details

# Watch for user interactions
python3 kg_context.py --watch

# Check recent messages from user
python3 kg_context.py --messages

# Get JSON output (for scripts)
python3 kg_context.py --json
```

**Example Output:**
```
======================================================================
🔍 CURRENT COLLABORATION CONTEXT
======================================================================

📍 User is viewing: security_mcp_server_security

   Name: MCP Server Security
   Type: security
   Complexity: high
   Description: Security controls for MCP server orchestration...

   Relationships:
     • Outgoing: 6 connections
     • Incoming: 3 connections
     • Outgoing types: secures
     • Incoming types: requires, enables

💬 User said:
   "Claude, analyze this node's relationships"

🖥️  View mode: graph

⏰ Last updated: 2025-10-30T16:30:00
======================================================================
```

### 2. `kg_execute.py` - Send Commands and Messages

**Purpose:** Claude uses this to send messages to you and modify the knowledge graph.

**Send Messages:**
```bash
# Simple message
python3 kg_execute.py msg "Analysis complete"

# Highlight specific nodes
python3 kg_execute.py msg "Found 3 weak relationships" \
    --highlight edge_1 edge_2 edge_3

# Request user action
python3 kg_execute.py msg "Approve adding best_practices field?" \
    --highlight security_mcp_server_security \
    --action-required
```

**Update Nodes:**
```bash
# Update single field
python3 kg_execute.py update-node security_mcp_server_security \
    --field best_practices \
    --value '["Use allowlisting", "Enable sandboxing", "Audit regularly"]' \
    --reason "Adding security best practices per user request"

# Update multiple fields
python3 kg_execute.py update-node feat_custom_commands \
    --field complexity --value '"medium"' \
    --field examples --value '["example1", "example2"]' \
    --reason "Completing missing metadata"
```

**Update Edges:**
```bash
python3 kg_execute.py update-edge e123 \
    --field weight --value 0.9 \
    --field confidence --value '"high"' \
    --reason "Strengthening relationship weight"
```

**Create Nodes:**
```bash
python3 kg_execute.py create-node \
    --id new_feature_123 \
    --type feature \
    --name "New Feature Name" \
    --description "Detailed description here" \
    --complexity medium
```

**Create Edges:**
```bash
python3 kg_execute.py create-edge \
    --id new_edge_456 \
    --from-node node_a \
    --to-node node_b \
    --type enables \
    --weight 0.8 \
    --description "Node A enables Node B"
```

**Delete Nodes/Edges:**
```bash
python3 kg_execute.py delete-node obsolete_node_id
python3 kg_execute.py delete-edge obsolete_edge_id
```

## Collaboration Workflow Examples

### Example 1: User Asks for Analysis

**User Actions:**
1. Clicks "MCP Server Security" node in graph
2. Types in chat: "Claude, analyze this node"

**Claude Actions:**
```bash
# Step 1: See what user is viewing
python3 kg_context.py

# Output shows:
# 📍 User is viewing: security_mcp_server_security
# 💬 User said: "Claude, analyze this node"

# Step 2: Analyze the node (using database queries, graph analysis, etc.)
# ... analysis logic ...

# Step 3: Send response
python3 kg_execute.py msg "Analyzing MCP Server Security node...

Found 6 'secures' relationships (weight 0.9-1.0):
- Multi-Server Orchestration (weight: 1.0)
- Tool Access Control (weight: 0.95)
- Sandboxing (weight: 0.9)
...

Suggestion: Add 'best_practices' field with security guidelines." \
--highlight sec_mcp_security pattern_mcp_multiserver sec_tool_access
```

**User sees:**
- Message appears in chat panel
- 3 nodes highlighted in graph with purple glow
- Can click highlighted nodes to explore

### Example 2: Claude Proactively Finds Issue

**Claude Actions:**
```bash
# Step 1: Analyze graph for quality issues
# (e.g., run query to find nodes missing complexity)

# Step 2: Notify user
python3 kg_execute.py msg "⚠️ Found 3 nodes missing 'complexity' field.
Should I analyze and set appropriate complexity levels?" \
--highlight prim_args_placeholder cmd_custom_analyze tool_filesystem_navigator \
--action-required

# Step 3: Wait for user response (check messages)
python3 kg_context.py --messages

# Step 4: If user approves, update nodes
python3 kg_execute.py update-node prim_args_placeholder \
    --field complexity --value '"low"' \
    --reason "Set missing complexity based on primitive type"

python3 kg_execute.py update-node cmd_custom_analyze \
    --field complexity --value '"medium"' \
    --reason "Set missing complexity based on command functionality"

python3 kg_execute.py update-node tool_filesystem_navigator \
    --field complexity --value '"high"' \
    --reason "Set missing complexity based on tool features"

# Step 5: Confirm completion
python3 kg_execute.py msg "✅ Updated 3 nodes with appropriate complexity levels.
All nodes now have complete metadata."
```

### Example 3: Batch Operations

**Claude Script:**
```python
#!/usr/bin/env python3
import subprocess
import json

# Find all nodes missing examples
nodes_query = 'SELECT id, name FROM nodes WHERE examples IS NULL AND type = "tool"'
# ... execute query, get results ...

# Notify user
subprocess.run([
    'python3', 'kg_execute.py', 'msg',
    f'Found {len(results)} tool nodes missing examples. Shall I generate examples?',
    '--highlight'] + [n['id'] for n in results] +
    ['--action-required']
)

# Wait for approval
# ... check messages ...

# Generate and add examples for each node
for node in results:
    examples = generate_examples(node)  # Your logic here

    subprocess.run([
        'python3', 'kg_execute.py', 'update-node', node['id'],
        '--field', 'examples',
        '--value', json.dumps(examples),
        '--reason', f'Generated examples for {node["name"]}'
    ])

# Confirm
subprocess.run([
    'python3', 'kg_execute.py', 'msg',
    f'✅ Added examples to {len(results)} tool nodes'
])
```

## Prerequisites

- Backend must be running on `http://localhost:8000`
- Python 3.6+ with `requests` library

## Installation

```bash
pip install requests

# Make scripts executable (optional)
chmod +x kg_context.py kg_execute.py
```

## Testing

```bash
# Test context reading (should show empty context initially)
python3 kg_context.py

# Test sending a message
python3 kg_execute.py msg "Hello from Claude!"

# Test node update (on test node)
python3 kg_execute.py update-node test_node_id \
    --field description --value '"Updated description"' \
    --reason "Testing update functionality"
```

## Troubleshooting

**Error: "Error connecting to backend"**
- Make sure backend is running: `cd ../backend && python3 main.py`
- Check if port 8000 is available
- Verify DATABASE_PATH in backend/.env

**Error: "Node not found"**
- Use `python3 kg_context.py` to see what nodes exist
- Check node ID spelling

**Error: "Invalid JSON"**
- JSON values must be properly escaped
- Use single quotes around JSON: `'["item1", "item2"]'`
- For strings, use double quotes inside: `'"string value"'`

## Advanced Usage

### Programmatic Access

```python
import requests

# Get context
response = requests.get('http://localhost:8000/api/context')
context = response.json()
print(f"User viewing: {context['active_node']}")

# Send message
requests.post('http://localhost:8000/api/chat/claude', json={
    'message': 'Analysis complete',
    'highlight_nodes': ['node1', 'node2']
})

# Execute command
requests.post('http://localhost:8000/api/command', json={
    'command_type': 'update_node',
    'node_id': 'some_node',
    'updates': {'complexity': 'high'},
    'reason': 'Updating complexity'
})
```

### Watch Mode for Collaboration

```bash
# In one terminal: Watch for user actions
python3 kg_context.py --watch

# In another terminal: Respond as needed
python3 kg_execute.py msg "Working on it..."
```

## Best Practices

1. **Always check context before responding** - Know what user is viewing
2. **Highlight relevant nodes** - Visual feedback is essential
3. **Provide clear messages** - Explain what you're doing and why
4. **Use --reason parameter** - Document why changes were made
5. **Request approval for destructive operations** - Use --action-required
6. **Test commands on non-critical nodes first** - Verify before batch operations

## API Reference

See full API documentation at: `http://localhost:8000/docs` (when backend is running)

---

**These scripts are the bridge between human visual intelligence and AI analytical power!**
