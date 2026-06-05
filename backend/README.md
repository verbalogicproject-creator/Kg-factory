# KG Factory Backend

FastAPI backend for graph data, collaboration, RAG Studio, embedders, and proposal review.

## Run

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python main.py
```

## Test

From the repository root, with the backend running:

```sh
./test_backend.sh
```

## Architecture Docs

- Backend overview: [../docs/architecture/backend/README.md](../docs/architecture/backend/README.md)
- API endpoints: [../docs/architecture/backend/api-endpoints.md](../docs/architecture/backend/api-endpoints.md)
- RAG pipeline: [../docs/architecture/backend/rag-pipeline.md](../docs/architecture/backend/rag-pipeline.md)
- Embedders: [../docs/architecture/backend/embedders.md](../docs/architecture/backend/embedders.md)
- Database: [../docs/architecture/backend/database.md](../docs/architecture/backend/database.md)
- Collaboration: [../docs/architecture/backend/collaboration.md](../docs/architecture/backend/collaboration.md)
- Editing guide: [../docs/architecture/backend/editing-guide.md](../docs/architecture/backend/editing-guide.md)

