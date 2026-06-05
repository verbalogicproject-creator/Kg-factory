#!/bin/bash
# Update KG Factory to use a specific database
# Usage: ./update_env_for_database.sh [database_id]
#
# Available databases:
#   - web-components (default)
#   - handbooks
#   - p-np
#   - integrated
#   - gemini-cli

DATABASE_ID="${1:-web-components}"

case "$DATABASE_ID" in
    web-components)
        DB_PATH="../../web-components/web-components-kg.db"
        echo "Switching to Web Components KG (1,770 nodes, 42,218 edges)"
        ;;
    handbooks)
        DB_PATH="../../handbooks/handbooks-kg.db"
        echo "Switching to Handbooks KG (890 nodes, 98 edges)"
        ;;
    p-np)
        DB_PATH="../../p=np/p-np-kg.db"
        echo "Switching to P=NP Research KG (94 nodes, 7 edges)"
        ;;
    integrated)
        DB_PATH="integrated-kg.db"
        echo "Switching to Integrated KG (284 nodes, 586 edges)"
        ;;
    gemini-cli)
        DB_PATH="../../gemini-cli-knowledge-graph.db"
        echo "Switching to Gemini CLI KG (81 nodes, 199 edges)"
        ;;
    *)
        echo "Error: Unknown database ID: $DATABASE_ID"
        echo ""
        echo "Available databases:"
        echo "  - web-components (default)"
        echo "  - handbooks"
        echo "  - p-np"
        echo "  - integrated"
        echo "  - gemini-cli"
        exit 1
        ;;
esac

# Update .env file
cat > .env << EOF
# Database
DATABASE_PATH=$DB_PATH

# Server
HOST=127.0.0.1
PORT=8000
RELOAD=true

# CORS
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
EOF

echo "✅ Updated .env with DATABASE_PATH=$DB_PATH"
echo ""
echo "Restart the backend to apply changes:"
echo "  cd /home/eyal/Documents/NLKE/kg-factory/backend"
echo "  source venv/bin/activate"
echo "  python3 main.py"
