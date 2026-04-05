"""Vector store wrapper with a Chroma backend and a local fallback."""

import importlib.util
import json
import math
import os
from typing import Dict, List, Optional


class VectorStore:
    """Wrapper around a persistent vector store for multimodal embeddings."""

    def __init__(self, persist_dir: str = "./chroma_data"):
        """
        Initialize the vector store with persistent storage.
        
        Args:
            persist_dir: Directory to persist vector store data
        """
        self.persist_dir = persist_dir
        os.makedirs(persist_dir, exist_ok=True)
        self.store_path = os.path.join(persist_dir, "vector_store.json")
        self._use_chromadb = importlib.util.find_spec("chromadb") is not None

        if self._use_chromadb:
            chromadb = importlib.import_module("chromadb")
            self.client = chromadb.PersistentClient(path=persist_dir)
            self.collection = self.client.get_or_create_collection(
                name="products",
                metadata={"hnsw:space": "cosine"},
            )
        else:
            self.client = None
            self.collection = None
            self._store = self._load_local_store()

    def _load_local_store(self) -> Dict[str, Dict]:
        if not os.path.exists(self.store_path):
            return {}

        try:
            with open(self.store_path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                return data
        except Exception as exc:
            print(f"Warning: could not load vector store fallback: {exc}")

        return {}

    def _save_local_store(self) -> None:
        with open(self.store_path, "w", encoding="utf-8") as handle:
            json.dump(self._store, handle)

    @staticmethod
    def _cosine_similarity(left: List[float], right: List[float]) -> float:
        if not left or not right:
            return 0.0

        numerator = sum(a * b for a, b in zip(left, right))
        left_norm = math.sqrt(sum(a * a for a in left))
        right_norm = math.sqrt(sum(b * b for b in right))
        denominator = left_norm * right_norm
        if denominator == 0:
            return 0.0
        return numerator / denominator

    def add_or_update_embedding(
        self,
        product_id: str,
        embedding: List[float],
        metadata: Dict,
    ) -> None:
        """
        Add or update a product embedding in the vector store.
        
        Args:
            product_id: Unique product identifier
            embedding: Vector embedding (list of floats)
            metadata: Product metadata to store with embedding
        """
        if self._use_chromadb:
            self.collection.upsert(
                ids=[product_id],
                embeddings=[embedding],
                metadatas=[metadata],
            )
            return

        self._store[product_id] = {
            "embedding": embedding,
            "metadata": metadata,
        }
        self._save_local_store()

    def delete_embedding(self, product_id: str) -> None:
        """
        Delete a product embedding from the vector store.
        
        Args:
            product_id: Unique product identifier
        """
        if self._use_chromadb:
            try:
                self.collection.delete(ids=[product_id])
            except Exception as e:
                print(f"Warning: Could not delete embedding for {product_id}: {e}")
            return

        if product_id in self._store:
            del self._store[product_id]
            self._save_local_store()

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filters: Optional[Dict] = None,
    ) -> List[Dict]:
        """
        Search for similar products using vector similarity.
        
        Args:
            query_embedding: Query vector embedding
            top_k: Number of results to return
            filters: Optional metadata filters (e.g., {"category": "Running Shoes"})
            
        Returns:
            List of results with product IDs, distances, and metadata
        """
        if self._use_chromadb:
            where_filter = filters if filters else None

            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where=where_filter,
            )

            formatted_results = []
            if results and results["ids"] and len(results["ids"]) > 0:
                for i, product_id in enumerate(results["ids"][0]):
                    distance = results["distances"][0][i] if results["distances"] else 0
                    metadata = results["metadatas"][0][i] if results["metadatas"] else {}
                    similarity_score = 1 - (distance / 2)

                    formatted_results.append({
                        "product_id": product_id,
                        "similarity_score": max(0, min(1, similarity_score)),
                        "metadata": metadata,
                    })

            return formatted_results

        formatted_results = []
        for product_id, record in self._store.items():
            metadata = record.get("metadata", {})
            if filters:
                matched = True
                for key, expected_value in filters.items():
                    if metadata.get(key) != expected_value:
                        matched = False
                        break
                if not matched:
                    continue

            similarity_score = self._cosine_similarity(query_embedding, record.get("embedding", []))
            formatted_results.append({
                "product_id": product_id,
                "similarity_score": similarity_score,
                "metadata": metadata,
            })

        formatted_results.sort(key=lambda item: item["similarity_score"], reverse=True)
        return formatted_results[:top_k]

    def get_all_embeddings(self) -> List[Dict]:
        """
        Get all embeddings in the vector store.
        
        Returns:
            List of all products with their metadata
        """
        if self._use_chromadb:
            try:
                all_items = self.collection.get()

                results = []
                for i, product_id in enumerate(all_items.get("ids", [])):
                    results.append({
                        "product_id": product_id,
                        "metadata": all_items["metadatas"][i] if all_items.get("metadatas") else {},
                    })

                return results
            except Exception as e:
                print(f"Error retrieving all embeddings: {e}")
                return []

        return [
            {"product_id": product_id, "metadata": record.get("metadata", {})}
            for product_id, record in self._store.items()
        ]

    def delete_all(self) -> None:
        """Delete all embeddings from the vector store."""
        if self._use_chromadb:
            try:
                ids = self.collection.get()["ids"]
                if ids:
                    self.collection.delete(ids=ids)
            except Exception as e:
                print(f"Error deleting all embeddings: {e}")
            return

        self._store = {}
        self._save_local_store()

    def get_count(self) -> int:
        """Get total number of embeddings in the vector store."""
        if self._use_chromadb:
            try:
                return self.collection.count()
            except Exception as e:
                print(f"Error getting count: {e}")
                return 0

        return len(self._store)
