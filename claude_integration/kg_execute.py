#!/usr/bin/env python3
"""
Claude Integration: Command Executor

This script allows Claude to execute commands on the knowledge graph and send messages to the user.

Usage:
    # Send messages
    python3 kg_execute.py msg "Analysis complete"
    python3 kg_execute.py msg "Found 3 issues" --highlight node1 node2 node3

    # Update nodes
    python3 kg_execute.py update-node security_mcp_server_security \
        --field best_practices --value '["Use allowlisting", "Enable sandboxing"]'

    # Create nodes
    python3 kg_execute.py create-node --id new_node --type feature \
        --name "New Feature" --description "Description here"

    # Delete nodes/edges
    python3 kg_execute.py delete-node old_node_id
    python3 kg_execute.py delete-edge old_edge_id

Examples:
    # Tell user about findings
    python3 kg_execute.py msg "Found 5 nodes with missing complexity field"

    # Highlight specific nodes
    python3 kg_execute.py msg "These nodes need attention" \
        --highlight node1 node2 --action-required

    # Update a node field
    python3 kg_execute.py update-node feat_custom_commands \
        --field examples --value '["example1", "example2"]' \
        --reason "Adding missing examples"

    # Create a new relationship
    python3 kg_execute.py create-edge --from-node node1 --to-node node2 \
        --type enables --weight 0.8 --description "Node1 enables Node2"
"""

import requests
import json
import argparse
import sys
from typing import Optional, List, Dict, Any

API_BASE = "http://localhost:8000/api"


def send_message(
    message: str,
    highlight_nodes: Optional[List[str]] = None,
    action_required: bool = False
) -> bool:
    """Send a message from Claude to user"""
    try:
        payload = {
            "message": message,
            "highlight_nodes": highlight_nodes or [],
            "action_required": action_required
        }

        response = requests.post(
            f"{API_BASE}/chat/claude",
            json=payload,
            timeout=5
        )
        response.raise_for_status()
        result = response.json()

        print(f"✅ Message sent (ID: {result['message_id']})")
        print(f"   Timestamp: {result['timestamp']}")

        if highlight_nodes:
            print(f"   Highlighted: {', '.join(highlight_nodes)}")

        return True

    except requests.exceptions.RequestException as e:
        print(f"❌ Error sending message: {e}")
        return False


def update_node(
    node_id: str,
    updates: Dict[str, Any],
    reason: Optional[str] = None
) -> bool:
    """Update a node"""
    try:
        payload = {
            "command_type": "update_node",
            "node_id": node_id,
            "updates": updates,
            "reason": reason or f"Updating node {node_id}"
        }

        response = requests.post(
            f"{API_BASE}/command",
            json=payload,
            timeout=5
        )
        response.raise_for_status()
        result = response.json()

        if result.get('success'):
            print(f"✅ {result['message']}")
            if result.get('changes'):
                print(f"   Changes: {', '.join(result['changes'])}")
            return True
        else:
            print(f"❌ Update failed: {result.get('error', 'Unknown error')}")
            return False

    except requests.exceptions.RequestException as e:
        print(f"❌ Error updating node: {e}")
        return False


def update_edge(
    edge_id: str,
    updates: Dict[str, Any],
    reason: Optional[str] = None
) -> bool:
    """Update an edge"""
    try:
        payload = {
            "command_type": "update_edge",
            "edge_id": edge_id,
            "updates": updates,
            "reason": reason or f"Updating edge {edge_id}"
        }

        response = requests.post(
            f"{API_BASE}/command",
            json=payload,
            timeout=5
        )
        response.raise_for_status()
        result = response.json()

        if result.get('success'):
            print(f"✅ {result['message']}")
            return True
        else:
            print(f"❌ Update failed: {result.get('error', 'Unknown error')}")
            return False

    except requests.exceptions.RequestException as e:
        print(f"❌ Error updating edge: {e}")
        return False


def create_node(node_data: Dict[str, Any]) -> bool:
    """Create a new node"""
    try:
        payload = {
            "command_type": "create_node",
            "updates": node_data,
            "reason": f"Creating new node: {node_data.get('name', node_data.get('id'))}"
        }

        response = requests.post(
            f"{API_BASE}/command",
            json=payload,
            timeout=5
        )
        response.raise_for_status()
        result = response.json()

        if result.get('success'):
            print(f"✅ {result['message']}")
            return True
        else:
            print(f"❌ Creation failed: {result.get('error', 'Unknown error')}")
            return False

    except requests.exceptions.RequestException as e:
        print(f"❌ Error creating node: {e}")
        return False


def create_edge(edge_data: Dict[str, Any]) -> bool:
    """Create a new edge"""
    try:
        payload = {
            "command_type": "create_edge",
            "updates": edge_data,
            "reason": f"Creating new edge from {edge_data.get('from_node')} to {edge_data.get('to_node')}"
        }

        response = requests.post(
            f"{API_BASE}/command",
            json=payload,
            timeout=5
        )
        response.raise_for_status()
        result = response.json()

        if result.get('success'):
            print(f"✅ {result['message']}")
            return True
        else:
            print(f"❌ Creation failed: {result.get('error', 'Unknown error')}")
            return False

    except requests.exceptions.RequestException as e:
        print(f"❌ Error creating edge: {e}")
        return False


def delete_node(node_id: str) -> bool:
    """Delete a node"""
    try:
        payload = {
            "command_type": "delete_node",
            "node_id": node_id,
            "reason": f"Deleting node {node_id}"
        }

        response = requests.post(
            f"{API_BASE}/command",
            json=payload,
            timeout=5
        )
        response.raise_for_status()
        result = response.json()

        if result.get('success'):
            print(f"✅ {result['message']}")
            return True
        else:
            print(f"❌ Deletion failed: {result.get('error', 'Unknown error')}")
            return False

    except requests.exceptions.RequestException as e:
        print(f"❌ Error deleting node: {e}")
        return False


def delete_edge(edge_id: str) -> bool:
    """Delete an edge"""
    try:
        payload = {
            "command_type": "delete_edge",
            "edge_id": edge_id,
            "reason": f"Deleting edge {edge_id}"
        }

        response = requests.post(
            f"{API_BASE}/command",
            json=payload,
            timeout=5
        )
        response.raise_for_status()
        result = response.json()

        if result.get('success'):
            print(f"✅ {result['message']}")
            return True
        else:
            print(f"❌ Deletion failed: {result.get('error', 'Unknown error')}")
            return False

    except requests.exceptions.RequestException as e:
        print(f"❌ Error deleting edge: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Execute commands on knowledge graph (for Claude)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    subparsers = parser.add_subparsers(dest='command', help='Command to execute')

    # Message command
    msg_parser = subparsers.add_parser('msg', help='Send message to user')
    msg_parser.add_argument('message', help='Message text')
    msg_parser.add_argument('--highlight', nargs='+', help='Node IDs to highlight')
    msg_parser.add_argument('--action-required', action='store_true',
                           help='Mark as requiring user action')

    # Update node command
    update_node_parser = subparsers.add_parser('update-node', help='Update a node')
    update_node_parser.add_argument('node_id', help='Node ID to update')
    update_node_parser.add_argument('--field', action='append', help='Field to update')
    update_node_parser.add_argument('--value', action='append', help='New value (JSON)')
    update_node_parser.add_argument('--reason', help='Reason for update')

    # Update edge command
    update_edge_parser = subparsers.add_parser('update-edge', help='Update an edge')
    update_edge_parser.add_argument('edge_id', help='Edge ID to update')
    update_edge_parser.add_argument('--field', action='append', help='Field to update')
    update_edge_parser.add_argument('--value', action='append', help='New value (JSON)')
    update_edge_parser.add_argument('--reason', help='Reason for update')

    # Create node command
    create_node_parser = subparsers.add_parser('create-node', help='Create a new node')
    create_node_parser.add_argument('--id', required=True, help='Node ID')
    create_node_parser.add_argument('--type', required=True, help='Node type')
    create_node_parser.add_argument('--name', required=True, help='Node name')
    create_node_parser.add_argument('--description', required=True, help='Node description')
    create_node_parser.add_argument('--complexity', help='Complexity level')
    create_node_parser.add_argument('--json', help='Full node data as JSON')

    # Create edge command
    create_edge_parser = subparsers.add_parser('create-edge', help='Create a new edge')
    create_edge_parser.add_argument('--id', required=True, help='Edge ID')
    create_edge_parser.add_argument('--from-node', required=True, help='Source node ID')
    create_edge_parser.add_argument('--to-node', required=True, help='Target node ID')
    create_edge_parser.add_argument('--type', required=True, help='Edge type')
    create_edge_parser.add_argument('--weight', type=float, default=0.5, help='Edge weight')
    create_edge_parser.add_argument('--description', required=True, help='Edge description')
    create_edge_parser.add_argument('--json', help='Full edge data as JSON')

    # Delete commands
    delete_node_parser = subparsers.add_parser('delete-node', help='Delete a node')
    delete_node_parser.add_argument('node_id', help='Node ID to delete')

    delete_edge_parser = subparsers.add_parser('delete-edge', help='Delete an edge')
    delete_edge_parser.add_argument('edge_id', help='Edge ID to delete')

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Execute command
    success = False

    if args.command == 'msg':
        success = send_message(
            args.message,
            args.highlight,
            args.action_required
        )

    elif args.command == 'update-node':
        if not args.field or not args.value:
            print("❌ Error: --field and --value are required")
            sys.exit(1)

        if len(args.field) != len(args.value):
            print("❌ Error: Number of fields must match number of values")
            sys.exit(1)

        updates = {}
        for field, value in zip(args.field, args.value):
            # Try to parse as JSON
            try:
                updates[field] = json.loads(value)
            except json.JSONDecodeError:
                # Use as string
                updates[field] = value

        success = update_node(args.node_id, updates, args.reason)

    elif args.command == 'update-edge':
        if not args.field or not args.value:
            print("❌ Error: --field and --value are required")
            sys.exit(1)

        updates = {}
        for field, value in zip(args.field, args.value):
            try:
                updates[field] = json.loads(value)
            except json.JSONDecodeError:
                updates[field] = value

        success = update_edge(args.edge_id, updates, args.reason)

    elif args.command == 'create-node':
        if args.json:
            node_data = json.loads(args.json)
        else:
            node_data = {
                'id': args.id,
                'type': args.type,
                'name': args.name,
                'description': args.description
            }
            if args.complexity:
                node_data['complexity'] = args.complexity

        success = create_node(node_data)

    elif args.command == 'create-edge':
        if args.json:
            edge_data = json.loads(args.json)
        else:
            edge_data = {
                'id': args.id,
                'from_node': getattr(args, 'from_node'),
                'to_node': getattr(args, 'to_node'),
                'type': args.type,
                'weight': args.weight,
                'description': args.description
            }

        success = create_edge(edge_data)

    elif args.command == 'delete-node':
        success = delete_node(args.node_id)

    elif args.command == 'delete-edge':
        success = delete_edge(args.edge_id)

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
