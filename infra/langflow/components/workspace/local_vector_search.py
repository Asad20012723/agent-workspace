import hashlib
import threading
from pathlib import Path

from lfx.custom.custom_component.component import Component
from lfx.io import HandleInput, IntInput, MessageTextInput, Output
from lfx.schema.message import Message

STORE = "/app/langflow/local_vectors"  # inside Langflow's persistent volume
_LOCK = threading.Lock()  # on-disk Qdrant allows one open client at a time


class LocalVectorSearch(Component):
    display_name = "Local Vector Search"
    description = "Embeds chunks into an on-disk Qdrant store and returns the best matches with their sources."
    icon = "database"
    name = "LocalVectorSearch"

    inputs = [
        HandleInput(name="chunks", display_name="Chunks", input_types=["Table", "DataFrame", "Data", "JSON"], required=True),
        HandleInput(name="embedding", display_name="Embedding", input_types=["Embeddings"], required=True),
        MessageTextInput(name="query", display_name="Question", required=True),
        IntInput(name="top_k", display_name="Results", value=3),
    ]
    outputs = [
        Output(name="context", display_name="Context", method="build_context"),
        Output(name="sources", display_name="Sources", method="build_sources"),
    ]

    def _rows(self) -> list[dict]:
        data = self.chunks
        if hasattr(data, "to_dict") and hasattr(data, "columns"):
            return data.to_dict(orient="records")
        items = data if isinstance(data, list) else [data]
        return [dict(getattr(i, "data", i)) for i in items]

    @staticmethod
    def _source(row: dict) -> str:
        for key in ("filename", "file_name", "file_path", "source", "name"):
            value = row.get(key)
            if isinstance(value, str) and value:
                return Path(value).name
        return "document"

    def _search(self) -> list[dict]:
        if getattr(self, "_hits", None) is not None:
            return self._hits
        from qdrant_client import QdrantClient
        from qdrant_client.models import Distance, PointStruct, VectorParams

        chunks = [
            {"text": str(r["text"]), "source": self._source(r)} for r in self._rows() if str(r.get("text") or "").strip()
        ]
        if not chunks:
            raise ValueError("The document has no readable text.")
        for i, c in enumerate(chunks, 1):
            c["part"] = i
        query_vector = self.embedding.embed_query(self.query)
        digest = hashlib.sha256(repr((len(query_vector), chunks)).encode()).hexdigest()[:24]
        with _LOCK:
            client = QdrantClient(path=STORE)
            try:
                if not client.collection_exists(digest):  # unchanged documents are not embedded again
                    vectors = self.embedding.embed_documents([c["text"] for c in chunks])
                    client.create_collection(digest, vectors_config=VectorParams(size=len(query_vector), distance=Distance.COSINE))
                    client.upsert(digest, [PointStruct(id=i, vector=v, payload=c) for i, (v, c) in enumerate(zip(vectors, chunks, strict=True))])
                found = client.query_points(digest, query=query_vector, limit=self.top_k).points
            finally:
                client.close()
        self._hits = [{**p.payload, "score": round(p.score, 3)} for p in found]
        return self._hits

    def build_context(self) -> Message:
        return Message(text="\n\n".join(f"[{i}] {h['text']}" for i, h in enumerate(self._search(), 1)))

    def build_sources(self) -> Message:
        lines = []
        for i, h in enumerate(self._search(), 1):
            quote = " ".join(h["text"].split())
            quote = quote[:140] + ("..." if len(quote) > 140 else "")
            lines.append(f'[{i}] {h["source"]}, part {h["part"]}: "{quote}"')
        return Message(text="\n".join(lines))
