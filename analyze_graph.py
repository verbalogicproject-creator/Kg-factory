#!/usr/bin/env python3
"""
Analyze Knowledge Graph - No GUI Required

Run analyses directly against the database or API
"""

import sqlite3
import sys

DB_PATH = "/home/eyal/Documents/NLKE/gemini-cli-knowledge-graph.db"

def analyze_node_centrality():
    """Find most central/connected nodes"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            n.id,
            n.name,
            n.type,
            COUNT(DISTINCT e1.id) + COUNT(DISTINCT e2.id) as connections
        FROM nodes n
        LEFT JOIN edges e1 ON n.id = e1.from_node
        LEFT JOIN edges e2 ON n.id = e2.to_node
        GROUP BY n.id
        ORDER BY connections DESC
        LIMIT 10
    """)

    print("\n🌟 TOP 10 MOST CONNECTED NODES (Network Centrality)")
    print("=" * 70)
    for row in cursor.fetchall():
        node_id, name, node_type, connections = row
        print(f"{name[:45]:45} {node_type:12} {connections:3} connections")

    conn.close()

def analyze_relationship_patterns():
    """Find common relationship patterns"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT e.type, AVG(e.weight), COUNT(*), MIN(e.weight), MAX(e.weight)
        FROM edges e
        GROUP BY e.type
        ORDER BY COUNT(*) DESC
    """)

    print("\n\n🔗 RELATIONSHIP PATTERN ANALYSIS")
    print("=" * 70)
    print(f"{'Type':20} {'Count':>8} {'Avg Weight':>12} {'Min':>8} {'Max':>8}")
    print("-" * 70)

    for row in cursor.fetchall():
        edge_type, avg_weight, count, min_w, max_w = row
        print(f"{edge_type:20} {count:8} {avg_weight:12.2f} {min_w:8.2f} {max_w:8.2f}")

    conn.close()

def find_orphan_nodes():
    """Find nodes with no connections"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT n.id, n.name, n.type
        FROM nodes n
        WHERE n.id NOT IN (SELECT from_node FROM edges)
          AND n.id NOT IN (SELECT to_node FROM edges)
    """)

    orphans = cursor.fetchall()

    print("\n\n🔍 ISOLATED NODES (No Connections)")
    print("=" * 70)
    if orphans:
        for node_id, name, node_type in orphans:
            print(f"  {name} ({node_type})")
    else:
        print("  ✅ No orphan nodes - fully connected graph!")

    conn.close()

def analyze_complexity_distribution():
    """Analyze complexity levels"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT complexity, COUNT(*)
        FROM nodes
        WHERE complexity IS NOT NULL
        GROUP BY complexity
        ORDER BY
            CASE complexity
                WHEN 'low' THEN 1
                WHEN 'medium' THEN 2
                WHEN 'high' THEN 3
                WHEN 'expert' THEN 4
            END
    """)

    print("\n\n📊 COMPLEXITY DISTRIBUTION")
    print("=" * 70)

    total = 0
    for complexity, count in cursor.fetchall():
        bar = "█" * (count // 2)
        print(f"{complexity:10} {count:3} nodes {bar}")
        total += count

    cursor.execute("SELECT COUNT(*) FROM nodes WHERE complexity IS NULL")
    missing = cursor.fetchone()[0]
    if missing > 0:
        print(f"{'(missing)':10} {missing:3} nodes")

    conn.close()

def analyze_security_coverage():
    """Check security-related coverage"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Find security nodes and what they secure
    cursor.execute("""
        SELECT
            n.name as security_feature,
            GROUP_CONCAT(tn.name, ', ') as secures_what
        FROM nodes n
        JOIN edges e ON n.id = e.from_node AND e.type = 'secures'
        JOIN nodes tn ON e.to_node = tn.id
        WHERE n.type = 'security'
        GROUP BY n.id
    """)

    print("\n\n🔒 SECURITY COVERAGE ANALYSIS")
    print("=" * 70)

    for security_feature, secures_what in cursor.fetchall():
        print(f"\n{security_feature}:")
        for item in secures_what.split(', ')[:3]:
            print(f"  • {item}")

    conn.close()

if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("KNOWLEDGE GRAPH COMPREHENSIVE ANALYSIS")
    print("No GUI Required - Direct Database Analysis")
    print("=" * 70)

    analyze_node_centrality()
    analyze_relationship_patterns()
    find_orphan_nodes()
    analyze_complexity_distribution()
    analyze_security_coverage()

    print("\n" + "=" * 70)
    print("Analysis Complete!")
    print("=" * 70 + "\n")
