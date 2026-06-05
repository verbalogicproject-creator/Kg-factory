import hashlib
import json
import math
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
MODELS_DIR = ROOT_DIR / "models"
TOKEN_RE = re.compile(r"[a-zA-Z0-9_]+")
HASH_DIMENSIONS = 256

load_dotenv()
load_dotenv(ROOT_DIR / "frontend" / "knowledge-graph-factory" / ".env.local", override=True)
load_dotenv(ROOT_DIR / ".env.local", override=True)
load_dotenv(BACKEND_DIR / ".env.local", override=True)


class ProviderError(RuntimeError):
    pass


def _normalize(vector: List[float]) -> List[float]:
    length = math.sqrt(sum(value * value for value in vector))
    if not length:
        return vector
    return [value / length for value in vector]


def _hash_index(value: str) -> int:
    return int(hashlib.md5(value.encode("utf-8")).hexdigest()[:8], 16) % HASH_DIMENSIONS


def _tokenize(text: str) -> List[str]:
    raw_tokens = [token.lower() for token in TOKEN_RE.findall(text)]
    tokens: List[str] = []
    for token in raw_tokens:
        if len(token) <= 2:
            continue
        tokens.append(token)
        if token.endswith("ing") and len(token) > 5:
            tokens.append(token[:-3])
        elif token.endswith("ed") and len(token) > 4:
            tokens.append(token[:-2])
        elif token.endswith("s") and len(token) > 4:
            tokens.append(token[:-1])
    return tokens


def hash_embedding(text: str) -> List[float]:
    vector = [0.0] * HASH_DIMENSIONS
    for token in _tokenize(text):
        vector[_hash_index(f"tok:{token}")] += 1.0
        if len(token) >= 5:
            for index in range(0, len(token) - 2):
                vector[_hash_index(f"tri:{token[index:index + 3]}")] += 0.25
    return _normalize(vector)


class EmbeddingProvider:
    provider_id = "base"
    model_id = "base"
    dimensions: Optional[int] = None

    def available(self) -> bool:
        return False

    def status(self) -> Dict[str, Any]:
        return {
            "id": self.provider_id,
            "model_id": self.model_id,
            "available": self.available(),
            "dimensions": self.dimensions,
        }

    def embed(self, texts: List[str], purpose: str = "document") -> List[List[float]]:
        raise NotImplementedError

    def embed_one(self, text: str, purpose: str = "document") -> List[float]:
        return self.embed([text], purpose=purpose)[0]


class HashEmbeddingProvider(EmbeddingProvider):
    provider_id = "local_hash"
    model_id = "local_hash_v1"
    dimensions = HASH_DIMENSIONS

    def available(self) -> bool:
        return True

    def embed(self, texts: List[str], purpose: str = "document") -> List[List[float]]:
        return [hash_embedding(text) for text in texts]


class OnnxEmbeddingProvider(EmbeddingProvider):
    def __init__(
        self,
        provider_id: str,
        model_id: str,
        model_dir: Path,
        model_file: str,
        max_length: int,
        dimensions: int,
    ):
        self.provider_id = provider_id
        self.model_id = model_id
        self.model_dir = model_dir
        self.model_file = model_file
        self.max_length = max_length
        self.dimensions = dimensions
        self._session = None
        self._tokenizer = None
        self._input_names: List[str] = []

    def available(self) -> bool:
        return (self.model_dir / self.model_file).exists() and (self.model_dir / "tokenizer.json").exists()

    def status(self) -> Dict[str, Any]:
        data = super().status()
        data.update({
            "kind": "onnx",
            "model_path": str(self.model_dir / self.model_file),
        })
        return data

    def _load(self) -> None:
        if self._session is not None and self._tokenizer is not None:
            return
        if not self.available():
            raise ProviderError(f"{self.provider_id} model files are missing")
        try:
            import numpy as np
            import onnxruntime as ort
            from tokenizers import Tokenizer
        except Exception as exc:
            raise ProviderError(f"{self.provider_id} runtime import failed: {exc}") from exc

        self._np = np
        self._tokenizer = Tokenizer.from_file(str(self.model_dir / "tokenizer.json"))
        self._tokenizer.enable_truncation(max_length=self.max_length)
        self._tokenizer.enable_padding()
        self._session = ort.InferenceSession(
            str(self.model_dir / self.model_file),
            providers=["CPUExecutionProvider"],
        )
        self._input_names = [item.name for item in self._session.get_inputs()]
        for output in self._session.get_outputs():
            if output.name == "sentence_embedding" and len(output.shape) >= 2:
                dim = output.shape[-1]
                if isinstance(dim, int):
                    self.dimensions = dim

    def embed(self, texts: List[str], purpose: str = "document") -> List[List[float]]:
        if not texts:
            return []
        self._load()
        encodings = self._tokenizer.encode_batch(texts)
        inputs = {
            "input_ids": self._np.array([encoding.ids for encoding in encodings], dtype=self._np.int64),
            "attention_mask": self._np.array([encoding.attention_mask for encoding in encodings], dtype=self._np.int64),
        }
        if "token_type_ids" in self._input_names:
            inputs["token_type_ids"] = self._np.array([encoding.type_ids for encoding in encodings], dtype=self._np.int64)
        outputs = self._session.run(["sentence_embedding"], inputs)[0]
        return [_normalize(row.astype(float).tolist()) for row in outputs]


class GgufHttpEmbeddingProvider(EmbeddingProvider):
    def __init__(
        self,
        provider_id: str,
        model_id: str,
        model_path: Path,
        url_env: str,
        query_prefix: str = "",
        document_prefix: str = "",
    ):
        self.provider_id = provider_id
        self.model_id = model_id
        self.model_path = model_path
        self.url_env = url_env
        self.query_prefix = query_prefix
        self.document_prefix = document_prefix

    @property
    def url(self) -> str:
        return os.getenv(self.url_env, "").strip()

    def available(self) -> bool:
        return bool(self.url) and self.model_path.exists()

    def status(self) -> Dict[str, Any]:
        data = super().status()
        data.update({
            "kind": "gguf_http",
            "model_path": str(self.model_path),
            "url_configured": bool(self.url),
            "url_env": self.url_env,
        })
        return data

    def _extract_vectors(self, payload: Any) -> List[List[float]]:
        def flatten(value: Any) -> List[float]:
            if isinstance(value, list) and value and isinstance(value[0], list):
                return value[0]
            return value

        if isinstance(payload, dict):
            if "embedding" in payload:
                return [flatten(payload["embedding"])]
            if "embeddings" in payload:
                return [flatten(item) for item in payload["embeddings"]]
            if "data" in payload:
                return [flatten(item["embedding"]) for item in payload["data"]]
        if isinstance(payload, list):
            if payload and isinstance(payload[0], dict) and "embedding" in payload[0]:
                return [flatten(item["embedding"]) for item in payload]
            if payload and isinstance(payload[0], list):
                return [flatten(item) for item in payload]
        raise ProviderError(f"{self.provider_id} returned an unknown embedding payload")

    def embed(self, texts: List[str], purpose: str = "document") -> List[List[float]]:
        if not texts:
            return []
        if not self.url:
            raise ProviderError(f"{self.provider_id} requires {self.url_env}")
        prefix = self.query_prefix if purpose == "query" else self.document_prefix
        content: Any = [prefix + text for text in texts]
        if len(content) == 1:
            content = content[0]
        body = json.dumps({"content": content}).encode("utf-8")
        request = urllib.request.Request(
            self.url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=float(os.getenv("KG_EMBEDDING_HTTP_TIMEOUT", "30"))) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError) as exc:
            raise ProviderError(f"{self.provider_id} HTTP embedding failed: {exc}") from exc
        vectors = [_normalize([float(value) for value in vector]) for vector in self._extract_vectors(payload)]
        if len(vectors) != len(texts):
            raise ProviderError(f"{self.provider_id} returned {len(vectors)} vectors for {len(texts)} texts")
        self.dimensions = len(vectors[0]) if vectors else self.dimensions
        return vectors


class OpenAiEmbeddingProvider(EmbeddingProvider):
    provider_id = "openai"
    model_id = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")

    def available(self) -> bool:
        return bool(os.getenv("OPENAI_API_KEY"))

    def embed(self, texts: List[str], purpose: str = "document") -> List[List[float]]:
        if not self.available():
            raise ProviderError("OPENAI_API_KEY is not configured")
        try:
            from openai import OpenAI
        except Exception as exc:
            raise ProviderError(f"openai import failed: {exc}") from exc
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        response = client.embeddings.create(model=self.model_id, input=texts)
        vectors = [_normalize(item.embedding) for item in response.data]
        self.dimensions = len(vectors[0]) if vectors else self.dimensions
        return vectors


class GeminiEmbeddingProvider(EmbeddingProvider):
    provider_id = "gemini"
    model_id = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-2")
    dimensions = int(os.getenv("GEMINI_EMBEDDING_DIMENSIONS", "768"))

    def available(self) -> bool:
        return bool(os.getenv("GEMINI_API_KEY"))

    def embed(self, texts: List[str], purpose: str = "document") -> List[List[float]]:
        if not self.available():
            raise ProviderError("GEMINI_API_KEY is not configured")
        os.environ["GOOGLE_API_KEY"] = os.getenv("GEMINI_API_KEY", "")
        try:
            from google import genai
            from google.genai import types
        except Exception as exc:
            raise ProviderError(f"google.genai import failed: {exc}") from exc
        client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
        vectors: List[List[float]] = []
        for text in texts:
            content = text
            config = None
            if self.model_id == "gemini-embedding-2":
                if purpose == "query":
                    content = f"task: search result | query: {text}"
                else:
                    content = f"title: none | text: {text}"
                config = types.EmbedContentConfig(output_dimensionality=self.dimensions)
            response = client.models.embed_content(model=self.model_id, contents=content, config=config)
            embedding = getattr(response, "embedding", None)
            if embedding is None and getattr(response, "embeddings", None):
                embedding = response.embeddings[0]
            values = getattr(embedding, "values", embedding)
            vectors.append(_normalize([float(value) for value in values]))
        self.dimensions = len(vectors[0]) if vectors else self.dimensions
        return vectors


def build_embedding_providers() -> Dict[str, EmbeddingProvider]:
    return {
        "local_hash": HashEmbeddingProvider(),
        "onnx_minilm": OnnxEmbeddingProvider(
            "onnx_minilm",
            "all-MiniLM-L6-v2-onnx",
            MODELS_DIR / "onnx" / "all-minilm v2 onnx",
            "model.onnx",
            max_length=256,
            dimensions=384,
        ),
        "onnx_embeddinggemma": OnnxEmbeddingProvider(
            "onnx_embeddinggemma",
            "embeddinggemma-300m-onnx",
            MODELS_DIR / "onnx" / "embeddinggemma",
            "onnx/model_quantized.onnx",
            max_length=2048,
            dimensions=768,
        ),
        "gguf_bge": GgufHttpEmbeddingProvider(
            "gguf_bge",
            "bge-large-en-v1.5.Q4_K_M",
            MODELS_DIR / "gguf" / "bge-large" / "bge-large-en-v1.5.Q4_K_M.gguf",
            "KG_GGUF_BGE_EMBED_URL",
            query_prefix="Represent this sentence for searching relevant passages: ",
        ),
        "gguf_qwen": GgufHttpEmbeddingProvider(
            "gguf_qwen",
            "Qwen3-Embedding-0.6B-Q4_K_M",
            MODELS_DIR / "gguf" / "qwen" / "Qwen3-Embedding-0.6B-Q4_K_M.gguf",
            "KG_GGUF_QWEN_EMBED_URL",
        ),
        "openai": OpenAiEmbeddingProvider(),
        "gemini": GeminiEmbeddingProvider(),
    }


_PROVIDERS: Optional[Dict[str, EmbeddingProvider]] = None


def embedding_providers() -> Dict[str, EmbeddingProvider]:
    global _PROVIDERS
    if _PROVIDERS is None:
        _PROVIDERS = build_embedding_providers()
    return _PROVIDERS


def default_embedding_provider_id() -> str:
    return os.getenv("KG_EMBEDDING_PROVIDER", "onnx_minilm")


def embedding_provider_status() -> Dict[str, Any]:
    providers = embedding_providers()
    selected = default_embedding_provider_id()
    fallback_order = []
    for provider_id in [selected, "onnx_minilm", "local_hash"]:
        if provider_id not in fallback_order:
            fallback_order.append(provider_id)
    return {
        "selected": selected,
        "fallback_order": fallback_order,
        "providers": {provider_id: provider.status() for provider_id, provider in providers.items()},
    }


def get_embedding_provider(provider_id: Optional[str] = None) -> EmbeddingProvider:
    providers = embedding_providers()
    requested = provider_id or default_embedding_provider_id()
    provider = providers.get(requested)
    if provider and provider.available():
        return provider
    for fallback in [requested, "onnx_minilm", "local_hash"]:
        provider = providers.get(fallback)
        if provider and provider.available():
            return provider
    return providers["local_hash"]
