"""RAG retrieval logic - search vector store and rerank results."""

import json
import io
import re
from difflib import SequenceMatcher
from typing import Dict, List, Optional

from PIL import Image
from google import genai
from google.genai import types

from config import _load_dotenv_file
from database import Product, get_session
from ingest import fetch_image_from_url, generate_multimodal_embedding
from vector_store import VectorStore


_load_dotenv_file()
_GENAI_API_KEY = __import__("os").getenv("GEMINI_API_KEY", "")
_GENAI_CLIENT = genai.Client(api_key=_GENAI_API_KEY) if _GENAI_API_KEY else None


class RAGRetriever:
    """Retrieval component for RAG pipeline using vector similarity search."""

    def __init__(self):
        """Initialize retriever with vector store."""
        self.vector_store = VectorStore()
        self.db = get_session()

    def search(
        self,
        query_text: str,
        query_image_url: Optional[str] = None,
        top_k: int = 5,
        category_filter: Optional[str] = None,
        price_min: Optional[float] = None,
        price_max: Optional[float] = None,
    ) -> List[Dict]:
        """
        Search for relevant products using multimodal query.
        
        Args:
            query_text: Natural language search query
            query_image_url: Optional image URL for multimodal search
            top_k: Number of results to return
            category_filter: Optional category to filter by
            price_min: Optional minimum price filter
            price_max: Optional maximum price filter
            
        Returns:
            List of top-k relevant products with similarity scores
        """
        raw_query = (query_text or "").strip()
        image_only_query = bool(query_image_url) and not raw_query

        # Step 0: If query is image-only, infer short intent text from image.
        inferred_query = ""
        if image_only_query:
            inferred_query = self._infer_query_from_image(query_image_url)

        effective_query_text = raw_query or inferred_query

        # Step 1: Generate query embedding
        features = []  # Query has no features
        query_embedding = generate_multimodal_embedding(
            product_id="query",
            title=effective_query_text,
            description=effective_query_text,
            features=features,
            image_url=query_image_url or "",
        )

        # Step 2: Build metadata filters
        filters = None
        if category_filter:
            filters = {"category": category_filter}

        # Step 3: Search vector store
        candidate_k = max(100, top_k * 20)
        vector_results = self.vector_store.search(
            query_embedding=query_embedding,
            top_k=candidate_k,
            filters=filters,
        )
        vector_score_map = {
            row["product_id"]: float(row.get("similarity_score", 0.0))
            for row in vector_results
        }

        image_category_strength: Dict[str, float] = {}
        if image_only_query:
            # Use top vector candidates to infer dominant category intent for image-only search.
            top_for_intent = vector_results[: max(10, top_k * 3)]
            for row in top_for_intent:
                category = (row.get("metadata") or {}).get("category")
                if not category:
                    continue
                score = max(0.0, float(row.get("similarity_score", 0.0)))
                image_category_strength[category] = image_category_strength.get(category, 0.0) + score

            if image_category_strength:
                strongest = max(image_category_strength.values())
                if strongest > 0:
                    image_category_strength = {
                        category: value / strongest for category, value in image_category_strength.items()
                    }

        # Step 4: Load product candidates from DB (guarantees recall even when vectors are weak)
        db_query = self.db.query(Product)
        if category_filter:
            db_query = db_query.filter(Product.category == category_filter)

        candidates = db_query.all()

        # Step 5: Apply filters and compute hybrid score
        filtered_results = []
        query_tokens = self._tokenize(effective_query_text)
        query_lower = effective_query_text.strip().lower()
        query_specific = self._is_specific_query(query_tokens)
        image_only_query = bool(query_image_url) and not raw_query

        # If this is image-only and vector scores are flat/zero, use image-hash fallback ranking.
        image_score_map: Dict[str, float] = {}
        if image_only_query:
            max_vector = max((vector_score_map.get(p.product_id, 0.0) for p in candidates), default=0.0)
            if max_vector < 0.01:
                image_score_map = self._image_fallback_scores(query_image_url, candidates)

        query_normalized = self._normalize_text(query_lower)

        for db_product in candidates:
            # Apply price filters
            if price_min is not None and db_product.price < price_min:
                continue
            if price_max is not None and db_product.price > price_max:
                continue
            
            # Parse features
            try:
                features = json.loads(db_product.features)
            except:
                features = []

            vector_score = vector_score_map.get(db_product.product_id, 0.0)
            lexical_score = self._lexical_score(query_tokens, query_lower, {
                "title": db_product.title,
                "brand": db_product.brand,
                "category": db_product.category,
                "description": db_product.description,
                "features": features,
            })

            title_lower = db_product.title.lower()
            title_normalized = self._normalize_text(title_lower)

            # Query-title closeness calibration
            exact_title_match = query_normalized == title_normalized
            contains_full_phrase = bool(query_normalized and query_normalized in title_normalized)
            fuzzy_title = SequenceMatcher(None, query_normalized, title_normalized).ratio() if query_normalized else 0.0

            # For image-only queries, rank purely by vector relevance.
            if image_only_query:
                if image_score_map:
                    final_score = image_score_map.get(db_product.product_id, 0.0)
                else:
                    category_boost = 0.12 * image_category_strength.get(db_product.category, 0.0)
                    final_score = vector_score + category_boost
            else:
                blended = (0.75 * lexical_score) + (0.25 * vector_score)

                # Ensure exact and near-exact title matches receive appropriately high percentages.
                if exact_title_match:
                    final_score = max(blended, 0.99)
                elif contains_full_phrase and query_specific:
                    final_score = max(blended, 0.92)
                elif fuzzy_title >= 0.90 and query_specific:
                    final_score = max(blended, 0.88)
                elif fuzzy_title >= 0.80 and query_specific:
                    final_score = max(blended, 0.80)
                else:
                    final_score = blended
            
            filtered_results.append({
                "product_id": db_product.product_id,
                "title": db_product.title,
                "category": db_product.category,
                "brand": db_product.brand,
                "price": db_product.price,
                "rating": db_product.rating,
                "review_count": db_product.review_count,
                "description": db_product.description,
                "features": features,
                "image_url": db_product.image_url,
                "similarity_score": max(0.0, min(1.0, final_score)),
            })

        filtered_results.sort(key=lambda row: row["similarity_score"], reverse=True)
        return filtered_results[:top_k]

    def _infer_query_from_image(self, query_image_url: str) -> str:
        """Infer a short product-intent query from an uploaded image."""
        if _GENAI_CLIENT is None:
            return ""

        try:
            image_bytes = fetch_image_from_url(query_image_url)
            if image_bytes is None:
                return ""

            image = Image.open(io.BytesIO(image_bytes))
            mime_type = {
                "PNG": "image/png",
                "JPEG": "image/jpeg",
                "JPG": "image/jpeg",
                "WEBP": "image/webp",
            }.get((image.format or "").upper(), "image/jpeg")

            prompt = (
                "Identify the product type in this image for e-commerce search. "
                "Return only a short lowercase query phrase of 2-5 words "
                "(example: mechanical keyboard, yoga mat, wireless headphones)."
            )

            result = _GENAI_CLIENT.models.generate_content(
                model="gemini-2.0-flash",
                contents=[
                    types.Part(text=prompt),
                    types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                ],
                config=types.GenerateContentConfig(temperature=0.0),
            )

            inferred = (result.text or "").strip().lower()
            inferred = inferred.replace("\n", " ").replace('"', "").replace("'", "")
            return inferred[:80]
        except Exception:
            return ""

    def _image_fallback_scores(self, query_image_url: str, candidates: List[Product]) -> Dict[str, float]:
        """Fallback visual matching using average-hash similarity for image-only queries."""
        scores: Dict[str, float] = {}
        query_hash = self._download_and_hash(query_image_url)
        if query_hash is None:
            return scores

        for product in candidates:
            product_hash = self._download_and_hash(product.image_url)
            if product_hash is None:
                scores[product.product_id] = 0.0
                continue
            scores[product.product_id] = self._hash_similarity(query_hash, product_hash)

        return scores

    @staticmethod
    def _download_and_hash(image_url: str):
        try:
            image_bytes = fetch_image_from_url(image_url)
            if image_bytes is None:
                return None
            image = Image.open(io.BytesIO(image_bytes)).convert("L").resize((8, 8))
            pixels = list(image.getdata())
            avg = sum(pixels) / len(pixels)
            return [1 if px >= avg else 0 for px in pixels]
        except Exception:
            return None

    @staticmethod
    def _hash_similarity(hash_a, hash_b) -> float:
        if not hash_a or not hash_b or len(hash_a) != len(hash_b):
            return 0.0
        distance = sum(1 for a, b in zip(hash_a, hash_b) if a != b)
        return 1.0 - (distance / len(hash_a))

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        return [token for token in re.split(r"[^a-z0-9]+", text.lower()) if token]

    @staticmethod
    def _normalize_text(text: str) -> str:
        return " ".join(RAGRetriever._tokenize(text))

    @staticmethod
    def _is_specific_query(tokens: List[str]) -> bool:
        # Specific if query has at least 3 tokens, or contains at least one long token
        # (e.g., model/brand words) plus one more token.
        if len(tokens) >= 3:
            return True
        long_tokens = [token for token in tokens if len(token) >= 6]
        return len(tokens) >= 2 and len(long_tokens) >= 1

    def _lexical_score(self, query_tokens: List[str], query_lower: str, product: Dict) -> float:
        title = product.get("title", "").lower()
        brand = product.get("brand", "").lower()
        category = product.get("category", "").lower()
        description = product.get("description", "").lower()
        features = " ".join(product.get("features", [])).lower()

        combined_text = f"{title} {brand} {category} {description} {features}"
        title_tokens = set(self._tokenize(title))
        doc_tokens = set(self._tokenize(combined_text))

        if not query_tokens:
            return 0.0

        # Token match quality with stronger weight for title/brand/category
        token_hits = 0.0
        for token in query_tokens:
            if token in title_tokens:
                token_hits += 1.0
            elif token in doc_tokens:
                token_hits += 0.6
            elif token and token in title:
                token_hits += 0.5
            elif token and token in combined_text:
                token_hits += 0.3

        token_score = token_hits / len(query_tokens)

        # Exact phrase and fuzzy similarity to title help random free-text searches.
        phrase_score = 0.0
        if query_lower and query_lower in title:
            phrase_score = 1.0
        elif query_lower and query_lower in combined_text:
            phrase_score = 0.6

        fuzzy_title = SequenceMatcher(None, query_lower, title).ratio() if query_lower else 0.0

        # Small relevance boost for matching category/brand tokens.
        metadata_boost = 0.0
        for token in query_tokens:
            if token in brand:
                metadata_boost += 0.08
            if token in category:
                metadata_boost += 0.06

        category_adjustment = self._category_intent_adjustment(query_tokens, category)

        score = (0.55 * token_score) + (0.25 * phrase_score) + (0.20 * fuzzy_title) + metadata_boost + category_adjustment
        return max(0.0, min(1.0, score))

    @staticmethod
    def _category_intent_adjustment(query_tokens: List[str], product_category: str) -> float:
        category_keywords = {
            "wireless headphones": {
                "headphone", "headphones", "earbud", "earbuds", "airpod", "airpods", "air", "pods", "audio", "noise", "anc", "bass", "bluetooth", "headset"
            },
            "mechanical keyboards": {
                "keyboard", "keyboards", "mechanical", "switch", "typing", "qmk", "tkl"
            },
            "running shoes": {
                "shoe", "shoes", "running", "runner", "cushion", "cushioning", "flat", "feet", "trail", "sneaker", "sneakers"
            },
            "skincare serums": {
                "serum", "skincare", "vitamin", "retinol", "hyaluronic", "niacinamide", "skin", "face"
            },
            "protein supplements": {
                "protein", "whey", "supplement", "supplements", "bcaa", "preworkout", "vegan", "powder"
            },
            "laptop bags": {
                "laptop", "bag", "backpack", "sleeve", "carry", "briefcase"
            },
            "smart watches": {
                "watch", "smartwatch", "fitness", "gps", "wearable", "heart"
            },
            "yoga mats": {
                "yoga", "mat", "nonslip", "slip", "eco", "thick", "meditation"
            },
            "coffee makers": {
                "coffee", "espresso", "carafe", "brew", "maker", "kettle", "cappuccino"
            },
            "desk lamps": {
                "desk", "lamp", "light", "lighting", "ergonomic", "monitor", "wfh", "work"
            },
        }

        if not query_tokens:
            return 0.0

        token_set = set(query_tokens)
        scores = {}
        for cat, words in category_keywords.items():
            overlap = len(token_set & words)
            if overlap > 0:
                scores[cat] = overlap

        if not scores:
            return 0.0

        best_category = max(scores, key=scores.get)
        best_overlap = scores[best_category]
        normalized = min(1.0, best_overlap / max(1, len(token_set)))

        if product_category.strip().lower() == best_category:
            return 0.15 + (0.20 * normalized)

        if best_overlap >= 2:
            return -0.08

        return 0.0

    def get_product_by_id(self, product_id: str) -> Optional[Dict]:
        """Get full product details by ID."""
        db_product = self.db.query(Product).filter(
            Product.product_id == product_id
        ).first()
        
        if not db_product:
            return None
        
        try:
            features = json.loads(db_product.features)
        except:
            features = []
        
        return {
            "product_id": db_product.product_id,
            "title": db_product.title,
            "category": db_product.category,
            "brand": db_product.brand,
            "price": db_product.price,
            "rating": db_product.rating,
            "review_count": db_product.review_count,
            "description": db_product.description,
            "features": features,
            "image_url": db_product.image_url,
        }

    def close(self):
        """Close database session."""
        self.db.close()
