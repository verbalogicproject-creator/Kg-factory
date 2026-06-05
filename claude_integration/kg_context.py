#!/usr/bin/env python3
"""
Claude Integration: Context Reader

This script allows Claude to see what the user is currently viewing in the KG Factory GUI.

Usage:
    python3 kg_context.py                 # Get current context
    python3 kg_context.py --node-details  # Include full node details
    python3 kg_context.py --watch         # Continuously watch for changes

Examples:
    # Quick check what user is viewing
    python3 kg_context.py

    # Get detailed info about active node
    python3 kg_context.py --node-details

    # Watch for user interactions
    python3 kg_context.py --watch --interval 2
"""

import requests
import json
import argparse
import time
from typing import Dict, Any, Optional

API_BASE = "http://localhost:8000/api"


def get_context() -> Dict[str, Any]:
    """Get current collaboration context from backend"""
    try:
        response = requests.get(f"{API_BASE}/context", timeout=5)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"❌ Error connecting to backend: {e}")
        print("   Make sure the backend is running on http://localhost:8000")
        return None


def get_node_details(node_id: str) -> Optional[Dict[str, Any]]:
    """Get full details of a specific node"""
    try:
        response = requests.get(f"{API_BASE}/nodes/{node_id}", timeout=5)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"❌ Error fetching node {node_id}: {e}")
        return None


def get_node_relationships(node_id: str) -> Optional[Dict[str, Any]]:
    """Get relationships for a node"""
    try:
        response = requests.get(f"{API_BASE}/nodes/{node_id}/relationships", timeout=5)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"❌ Error fetching relationships for {node_id}: {e}")
        return None


def display_context(context: Dict[str, Any], show_node_details: bool = False):
    """Display context in a readable format"""
    print("=" * 70)
    print("🔍 CURRENT COLLABORATION CONTEXT")
    print("=" * 70)

    if not context:
        print("\n❌ No context available (backend not responding)")
        return

    # Active node
    if context.get('active_node'):
        print(f"\n📍 User is viewing: {context['active_node']}")

        if show_node_details:
            node = get_node_details(context['active_node'])
            if node:
                print(f"\n   Name: {node.get('name', 'N/A')}")
                print(f"   Type: {node.get('type', 'N/A')}")
                print(f"   Complexity: {node.get('complexity', 'N/A')}")
                print(f"   Description: {node.get('description', 'N/A')[:100]}...")

                # Relationships
                rels = get_node_relationships(context['active_node'])
                if rels:
                    print(f"\n   Relationships:")
                    print(f"     • Outgoing: {len(rels.get('outgoing', []))} connections")
                    print(f"     • Incoming: {len(rels.get('incoming', []))} connections")

                    # Show types of relationships
                    if rels.get('outgoing'):
                        edge_types = set(r['edge']['type'] for r in rels['outgoing'])
                        print(f"     • Outgoing types: {', '.join(sorted(edge_types))}")
                    if rels.get('incoming'):
                        edge_types = set(r['edge']['type'] for r in rels['incoming'])
                        print(f"     • Incoming types: {', '.join(sorted(edge_types))}")
    else:
        print("\n📍 No active node selected")

    # Selected nodes
    if context.get('selected_nodes'):
        count = len(context['selected_nodes'])
        print(f"\n✅ Selected nodes ({count}):")
        for node_id in context['selected_nodes'][:10]:  # Show max 10
            print(f"   • {node_id}")
        if count > 10:
            print(f"   ... and {count - 10} more")
    else:
        print("\n✅ No nodes selected")

    # User message
    if context.get('user_message'):
        print(f"\n💬 User said:")
        print(f'   "{context["user_message"]}"')

    # View mode
    view_mode = context.get('view_mode', 'unknown')
    print(f"\n🖥️  View mode: {view_mode}")

    # Filters
    if context.get('filters') and any(context['filters'].values()):
        print(f"\n🔍 Active filters:")
        for key, value in context['filters'].items():
            if value:
                print(f"   • {key}: {value}")

    # Timestamp
    if context.get('timestamp'):
        print(f"\n⏰ Last updated: {context['timestamp']}")

    print("\n" + "=" * 70)


def watch_context(interval: int = 2, show_node_details: bool = False):
    """Continuously watch for context changes"""
    print("👀 Watching for user interactions (Ctrl+C to stop)...\n")

    last_context = None

    try:
        while True:
            context = get_context()

            # Only display if context changed
            if context != last_context:
                print(f"\n🔔 Context changed at {time.strftime('%H:%M:%S')}")
                display_context(context, show_node_details)
                last_context = context

            time.sleep(interval)

    except KeyboardInterrupt:
        print("\n\n✅ Stopped watching")


def get_unread_messages() -> list:
    """Get unread messages from user"""
    try:
        response = requests.get(f"{API_BASE}/messages", timeout=5)
        response.raise_for_status()
        messages = response.json().get('messages', [])

        # Filter for user messages
        return [m for m in messages if m['sender'] == 'user']
    except requests.exceptions.RequestException as e:
        print(f"❌ Error fetching messages: {e}")
        return []


def display_messages():
    """Display recent messages"""
    messages = get_unread_messages()

    if not messages:
        print("\n📭 No recent messages from user")
        return

    print("\n" + "=" * 70)
    print("💬 RECENT MESSAGES FROM USER")
    print("=" * 70)

    for msg in messages[-5:]:  # Show last 5
        timestamp = msg.get('timestamp', 'Unknown time')
        message = msg.get('message', '')
        print(f"\n⏰ {timestamp}")
        print(f'   "{message}"')

        if msg.get('highlight_nodes'):
            print(f"   Highlighted: {', '.join(msg['highlight_nodes'])}")

    print("\n" + "=" * 70)


def main():
    parser = argparse.ArgumentParser(
        description="Read current collaboration context (for Claude)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument(
        '--node-details',
        action='store_true',
        help='Show full details of active node'
    )

    parser.add_argument(
        '--watch',
        action='store_true',
        help='Continuously watch for context changes'
    )

    parser.add_argument(
        '--interval',
        type=int,
        default=2,
        help='Watch interval in seconds (default: 2)'
    )

    parser.add_argument(
        '--messages',
        action='store_true',
        help='Show recent messages from user'
    )

    parser.add_argument(
        '--json',
        action='store_true',
        help='Output raw JSON (for programmatic use)'
    )

    args = parser.parse_args()

    if args.watch:
        watch_context(args.interval, args.node_details)
    elif args.messages:
        display_messages()
    else:
        context = get_context()

        if args.json:
            print(json.dumps(context, indent=2))
        else:
            display_context(context, args.node_details)


if __name__ == "__main__":
    main()
