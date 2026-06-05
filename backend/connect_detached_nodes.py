#!/usr/bin/env python3
"""
Agentic Workflow: Connect Detached Nodes
Finds all detached nodes and connects them using AI-powered suggestions
Only adds edges with confidence > 0.85
"""

import sqlite3
import json
import os
import google.generativeai as genai
from typing import List, Dict, Any

# Configuration
DB_PATH = "claude-cookbook-kg.db"
CONFIDENCE_THRESHOLD = 0.85
BATCH_SIZE = 10

# Initialize Gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY and GEMINI_API_KEY != "your_gemini_api_key_here":
    genai.configure(api_key=GEMINI_API_KEY)


def get_detached_nodes(conn) -> List[Dict[str, Any]]:
    """Find all nodes with 0 incoming and 0 outgoing edges"""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT n.id, n.name, n.type, n.description
        FROM nodes n
        WHERE NOT EXISTS (SELECT 1 FROM edges WHERE from_node = n.id)
          AND NOT EXISTS (SELECT 1 FROM edges WHERE to_node = n.id)
        ORDER BY n.type, n.name
    """)
    return [{"id": row[0], "name": row[1], "type": row[2], "description": row[3]}
            for row in cursor.fetchall()]


def get_well_connected_nodes(conn, limit=20) -> List[Dict[str, Any]]:
    """Get most well-connected nodes to use as connection targets"""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT n.id, n.name, n.type, n.description,
          (SELECT COUNT(*) FROM edges WHERE from_node = n.id OR to_node = n.id) as connections
        FROM nodes n
        WHERE (SELECT COUNT(*) FROM edges WHERE from_node = n.id OR to_node = n.id) > 0
        ORDER BY connections DESC
        LIMIT ?
    """, (limit,))
    return [{"id": row[0], "name": row[1], "type": row[2], "description": row[3], "connections": row[4]}
            for row in cursor.fetchall()]


def build_context(batch_nodes: List[Dict], target_nodes: List[Dict]) -> str:
    """Build context for AI"""
    context = "# Knowledge Graph Node Connection Task\n\n"

    context += "## Detached Nodes (need connections)\n"
    for node in batch_nodes:
        context += f"\n### {node['name']} ({node['type']})\n"
        context += f"ID: {node['id']}\n"
        if node.get('description'):
            context += f"Description: {node['description']}\n"

    context += "\n## Well-Connected Target Nodes\n"
    for node in target_nodes:
        context += f"\n### {node['name']} ({node['type']})\n"
        context += f"ID: {node['id']}\n"
        if node.get('description'):
            context += f"Description: {node['description']}\n"
        context += f"Current connections: {node.get('connections', 0)}\n"

    context += "\n## Task\n"
    context += "Connect the detached nodes to appropriate target nodes. Focus on:\n"
    context += "1. Which agent bases can serve which use cases\n"
    context += "2. Which capabilities enable which use cases\n"
    context += "3. Which SDK features support which use cases\n"
    context += "4. Natural relationships between similar use cases\n"

    return context


def get_ai_suggestions(batch_nodes: List[Dict], target_nodes: List[Dict], max_suggestions=25) -> List[Dict]:
    """Get edge suggestions from Gemini AI"""

    all_nodes = batch_nodes + target_nodes
    node_ids = [n['id'] for n in all_nodes]

    context = build_context(batch_nodes, target_nodes)

    prompt = f"""{context}

Please analyze these nodes and suggest meaningful relationships (edges) between them.
IMPORTANT: Focus on connecting the detached nodes to the well-connected target nodes.

For each suggestion, provide:
1. from_node: The ID of the source node
2. to_node: The ID of the target node
3. edge_type: A relationship type (e.g., "serves_use_case", "enables", "uses_feature", "requires")
4. description: A clear description of the relationship
5. confidence: A number between 0.0 and 1.0
6. reasoning: Your reasoning for this suggestion

Return ONLY a JSON array of suggestions. Example format:
[
  {{
    "from_node": "agent_base_research",
    "to_node": "use_case_data_analysis",
    "edge_type": "serves_use_case",
    "description": "Research agent base can serve data analysis use cases",
    "confidence": 0.9,
    "reasoning": "Data analysis is a core research capability"
  }}
]

Provide up to {max_suggestions} suggestions.
Available node IDs: {', '.join(node_ids)}

IMPORTANT: Return ONLY the JSON array, no markdown formatting or additional text.
"""

    try:
        model = genai.GenerativeModel('gemini-2.0-flash-exp')
        response = model.generate_content(prompt)

        # Parse response
        response_text = response.text.strip()

        # Remove markdown code blocks if present
        if response_text.startswith("```json"):
            response_text = response_text[7:]
        if response_text.startswith("```"):
            response_text = response_text[3:]
        if response_text.endswith("```"):
            response_text = response_text[:-3]
        response_text = response_text.strip()

        # Parse JSON
        suggestions = json.loads(response_text)

        # Validate suggestions
        valid_suggestions = []
        node_ids_set = set(node_ids)
        detached_ids = set(n['id'] for n in batch_nodes)

        for suggestion in suggestions:
            # Ensure required fields
            if all(k in suggestion for k in ['from_node', 'to_node', 'edge_type', 'description', 'confidence', 'reasoning']):
                # Validate node IDs exist
                if suggestion['from_node'] in node_ids_set and suggestion['to_node'] in node_ids_set:
                    # At least one end must be a detached node
                    if suggestion['from_node'] in detached_ids or suggestion['to_node'] in detached_ids:
                        # Ensure confidence is a float between 0 and 1
                        try:
                            suggestion['confidence'] = float(suggestion['confidence'])
                            suggestion['confidence'] = max(0.0, min(1.0, suggestion['confidence']))
                            valid_suggestions.append(suggestion)
                        except (ValueError, TypeError):
                            continue

        return valid_suggestions

    except Exception as e:
        print(f"Error getting AI suggestions: {e}")
        return []


def add_edge(conn, from_node: str, to_node: str, edge_type: str, confidence: float, reasoning: str) -> bool:
    """Add an edge to the database"""
    cursor = conn.cursor()
    try:
        metadata = json.dumps({
            "confidence": confidence,
            "reasoning": reasoning,
            "ai_suggested": True,
            "workflow": "agentic_detached_nodes_fix"
        })

        cursor.execute("""
            INSERT INTO edges (from_node, to_node, type, weight, metadata)
            VALUES (?, ?, ?, 1.0, ?)
        """, (from_node, to_node, edge_type, metadata))

        conn.commit()
        return True
    except Exception as e:
        print(f"Error adding edge {from_node} -> {to_node}: {e}")
        return False


def main():
    print("=" * 70)
    print("Agentic Workflow: Fix All Detached Nodes")
    print("=" * 70)

    # Connect to database
    conn = sqlite3.connect(DB_PATH)

    # Get detached nodes
    print("\n[1/5] Finding detached nodes...")
    detached_nodes = get_detached_nodes(conn)
    print(f"   Found {len(detached_nodes)} detached nodes")

    # Get well-connected nodes
    print("\n[2/5] Finding well-connected target nodes...")
    target_nodes = get_well_connected_nodes(conn, limit=15)
    print(f"   Found {len(target_nodes)} well-connected nodes")

    # Process in batches
    total_edges_added = 0
    total_high_confidence = 0

    num_batches = (len(detached_nodes) + BATCH_SIZE - 1) // BATCH_SIZE
    print(f"\n[3/5] Processing {num_batches} batches of ~{BATCH_SIZE} nodes each...")

    for batch_idx in range(num_batches):
        start_idx = batch_idx * BATCH_SIZE
        end_idx = min(start_idx + BATCH_SIZE, len(detached_nodes))
        batch = detached_nodes[start_idx:end_idx]

        print(f"\n   Batch {batch_idx + 1}/{num_batches}: Processing {len(batch)} nodes...")

        # Get AI suggestions
        suggestions = get_ai_suggestions(batch, target_nodes, max_suggestions=30)
        print(f"   Got {len(suggestions)} suggestions")

        # Filter and add high-confidence edges
        high_conf_suggestions = [s for s in suggestions if s['confidence'] > CONFIDENCE_THRESHOLD]
        print(f"   {len(high_conf_suggestions)} have confidence > {CONFIDENCE_THRESHOLD}")

        for suggestion in high_conf_suggestions:
            success = add_edge(
                conn,
                suggestion['from_node'],
                suggestion['to_node'],
                suggestion['edge_type'],
                suggestion['confidence'],
                suggestion['reasoning']
            )
            if success:
                total_edges_added += 1
                total_high_confidence += 1
                print(f"      ✓ {suggestion['from_node']} --[{suggestion['edge_type']}]--> {suggestion['to_node']} ({suggestion['confidence']:.2f})")

    # Verify results
    print("\n[4/5] Verifying results...")
    remaining_detached = get_detached_nodes(conn)
    print(f"   Remaining detached nodes: {len(remaining_detached)}")

    # Generate report
    print("\n[5/5] Workflow Complete!")
    print("=" * 70)
    print(f"Total edges added: {total_edges_added}")
    print(f"High-confidence edges (>{CONFIDENCE_THRESHOLD}): {total_high_confidence}")
    print(f"Nodes still detached: {len(remaining_detached)}")
    print(f"Nodes successfully connected: {len(detached_nodes) - len(remaining_detached)}")

    if remaining_detached:
        print("\nStill detached:")
        for node in remaining_detached[:10]:  # Show first 10
            print(f"  - {node['name']} ({node['type']})")
        if len(remaining_detached) > 10:
            print(f"  ... and {len(remaining_detached) - 10} more")

    conn.close()
    print("\n" + "=" * 70)


if __name__ == "__main__":
    main()
