#!/bin/bash
# Switch KG Factory to serve Claude Cookbook KG

echo "🔄 Switching KG Factory to Claude Cookbook KG..."

# Copy Claude config to .env
cp .env.claude .env

echo "✅ KG Factory configured to serve Claude Cookbook KG"
echo ""
echo "📊 Database: ../../claude-cookbook-kg/claude-cookbook-kg.db"
echo "   Expected: 142 nodes, 96 edges"
echo "   Includes: 7 orchestration meta-nodes"
echo ""
echo "🔄 Restart KG Factory backend to apply changes"
echo "   cd backend && python3 main.py"
