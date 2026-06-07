"""Semantic search engine using ChromaDB + all-MiniLM-L6-v2 embeddings."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from src.config import settings

logger = logging.getLogger(__name__)


class SemanticSearchEngine:
    """ChromaDB-based semantic search for scholarship descriptions."""

    def __init__(self, persist_dir: Path | str | None = None) -> None:
        self.persist_dir = Path(persist_dir) if persist_dir else settings.chroma_path_resolved
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self._client = None
        self._collection = None
        self._embedding_model = None

    def _get_client(self):
        """Lazy-initialize ChromaDB client."""
        if self._client is None:
            try:
                import chromadb
                self._client = chromadb.PersistentClient(path=str(self.persist_dir))
            except ImportError:
                logger.error("chromadb not installed. Install with: uv pip install chromadb")
                raise
        return self._client

    def _get_collection(self):
        """Get or create the scholarships collection."""
        if self._collection is None:
            client = self._get_client()
            self._collection = client.get_or_create_collection(
                name="scholarships",
                metadata={"description": "Scholarship descriptions for semantic search"},
            )
        return self._collection

    def _get_embedding_model(self):
        """Lazy-load the sentence transformer model."""
        if self._embedding_model is None:
            try:
                from sentence_transformers import SentenceTransformer
                logger.info(f"Loading embedding model: {settings.embedding_model}")
                self._embedding_model = SentenceTransformer(settings.embedding_model)
            except ImportError:
                logger.error("sentence-transformers not installed. Install with: uv pip install sentence-transformers")
                raise
        return self._embedding_model

    def embed_text(self, text: str) -> list[float]:
        """Generate embedding vector for a single text."""
        model = self._get_embedding_model()
        return model.encode(text).tolist()

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Generate embedding vectors for a batch of texts."""
        model = self._get_embedding_model()
        return model.encode(texts).tolist()

    def index_scholarships(self, scholarships: list[dict]) -> int:
        """Index a list of scholarship records into ChromaDB.

        Args:
            scholarships: List of scholarship dicts with 'id', 'title', 'description'

        Returns:
            Number of records indexed.
        """
        if not scholarships:
            return 0

        collection = self._get_collection()
        ids = []
        documents = []
        metadatas = []

        for s in scholarships:
            sid = s.get("id", "")
            if not sid:
                continue
            # Create searchable document from title + description + fields
            title = s.get("title", "")
            desc = s.get("description", "") or title
            fields = s.get("fields", "[]")
            if isinstance(fields, str):
                try:
                    import json
                    fields = json.loads(fields)
                except Exception:
                    fields = []
            doc = f"{title} {desc} {' '.join(fields)}"
            ids.append(sid)
            documents.append(doc)
            metadatas.append({
                "source_domain": s.get("source_domain", ""),
                "funding_type": s.get("funding_type", ""),
                "status": s.get("status", ""),
            })

        if not ids:
            return 0

        # Generate embeddings
        embeddings = self.embed_batch(documents)

        # Upsert into collection
        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

        logger.info(f"Indexed {len(ids)} scholarships into ChromaDB")
        return len(ids)

    def search(
        self,
        query: str,
        n_results: int = 20,
        filter_dict: dict | None = None,
    ) -> list[dict]:
        """Search for scholarships by semantic similarity.

        Args:
            query: Natural language query
            n_results: Maximum number of results to return
            filter_dict: Optional metadata filter (e.g., {"funding_type": "full"})

        Returns:
            List of dicts with 'id', 'document', 'distance', 'metadata'
        """
        collection = self._get_collection()
        query_embedding = self.embed_text(query)

        kwargs = {
            "query_embeddings": [query_embedding],
            "n_results": min(n_results, collection.count()) if collection.count() > 0 else n_results,
        }
        if filter_dict:
            kwargs["where"] = filter_dict

        results = collection.query(**kwargs)

        output = []
        for i in range(len(results["ids"][0])):
            output.append({
                "id": results["ids"][0][i],
                "document": results["documents"][0][i] if results["documents"] else "",
                "distance": results["distances"][0][i] if results["distances"] else None,
                "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
            })

        return output

    def hybrid_search(
        self,
        query: str,
        filter_results: list[dict],
        n_results: int = 20,
    ) -> list[dict]:
        """Combine semantic search with filter results using reciprocal rank fusion.

        Args:
            query: Natural language query
            filter_results: Results from FilterEngine (keyword search)
            n_results: Maximum number of results

        Returns:
            Merged and re-ranked list of scholarship dicts
        """
        # Get semantic results
        semantic_results = self.search(query, n_results=n_results * 2)

        if not filter_results and not semantic_results:
            return []

        # Build score maps using Reciprocal Rank Fusion
        k = 60  # RRF constant
        scores = {}

        # Add filter results (keyword search scores)
        for i, r in enumerate(filter_results):
            rid = r.get("id", "")
            if rid:
                scores[rid] = scores.get(rid, 0) + 1.0 / (k + i + 1)
                # Also store the full record
                if rid not in scores:
                    scores[rid] = 0
                scores[rid] = scores[rid] + 1.0 / (k + i + 1)

        # Add semantic search scores
        for i, r in enumerate(semantic_results):
            rid = r["id"]
            scores[rid] = scores.get(rid, 0) + 1.0 / (k + i + 1)

        # Merge: prefer records that appear in both
        result_map = {}
        for r in filter_results:
            result_map[r.get("id", "")] = r

        for r in semantic_results:
            if r["id"] not in result_map:
                result_map[r["id"]] = {
                    "id": r["id"],
                    "title": r["document"][:100],
                    "description": r["document"],
                    "source_domain": r.get("metadata", {}).get("source_domain", ""),
                    "funding_type": r.get("metadata", {}).get("funding_type", ""),
                }

        # Sort by RRF score
        ranked_ids = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
        return [result_map[rid] for rid in ranked_ids if rid in result_map][:n_results]

    def delete_scholarship(self, scholarship_id: str) -> None:
        """Remove a scholarship from the index."""
        collection = self._get_collection()
        collection.delete(ids=[scholarship_id])

    def count(self) -> int:
        """Return the number of indexed scholarships."""
        try:
            collection = self._get_collection()
            return collection.count()
        except Exception:
            return 0

    def rebuild_index(self, batch_size: int = 500) -> int:
        """Rebuild the entire index from the SQLite database.

        Args:
            batch_size: Number of records to process at a time

        Returns:
            Total number of records indexed.
        """
        from src.storage.database import get_connection

        logger.info("Rebuilding semantic search index...")
        conn = get_connection(settings.db_path_resolved)
        total = 0

        offset = 0
        while True:
            rows = conn.execute(
                "SELECT id, title, description, fields, source_domain, funding_type, status FROM scholarships LIMIT ? OFFSET ?",
                (batch_size, offset),
            ).fetchall()

            if not rows:
                break

            scholarships = [
                {
                    "id": row[0],
                    "title": row[1],
                    "description": row[2],
                    "fields": row[3],
                    "source_domain": row[4],
                    "funding_type": row[5],
                    "status": row[6],
                }
                for row in rows
            ]

            total += self.index_scholarships(scholarships)
            offset += batch_size
            logger.info(f"  Indexed {total} records so far...")

        conn.close()
        logger.info(f"Rebuild complete: {total} records indexed")
        return total
