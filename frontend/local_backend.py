"""Pure Python local backend for Streamlit-only deployment.

This module avoids importing the FastAPI/SQLAlchemy backend entirely so the
Streamlit Cloud app can run without any separate service.
"""

import csv
import io
import json
import os
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

import requests
from PIL import Image

try:
    from google import genai
    from google.genai import types
except Exception:
    genai = None
    types = None


FRONTEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = FRONTEND_DIR.parent
DATASET_FILE = REPO_ROOT / "dataset" / "products.json"
LOCAL_DB_FILE = FRONTEND_DIR / "local_products.json"
UPLOADS_DIR = FRONTEND_DIR / "uploads"
EXPORTS_DIR = FRONTEND_DIR / "exports"

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

_GENAI_CLIENT = None


@dataclass
class LocalResponse:
    """Small requests-like response object for Streamlit app compatibility."""

    payload: Optional[Any] = None
    status_code: int = 200
    content: bytes = b""

    def json(self):
        return self.payload


def _now_iso() -> str:
    return datetime.utcnow().isoformat()


def _load_seed_products() -> List[Dict[str, Any]]:
    if not DATASET_FILE.exists():
        return []
    with open(DATASET_FILE, "r", encoding="utf-8") as handle:
        payload = json.load(handle)

    if isinstance(payload, dict) and isinstance(payload.get("products"), list):
        products = payload["products"]
    elif isinstance(payload, list):
        products = payload
    else:
        return []
    normalized: List[Dict[str, Any]] = []
    for item in products:
        if not isinstance(item, dict):
            continue
        normalized.append({
            "product_id": str(item.get("product_id", "")).strip(),
            "title": str(item.get("title", "")),
            "category": str(item.get("category", "")),
            "brand": str(item.get("brand", "")),
            "price": float(item.get("price", 0.0)),
            "rating": float(item.get("rating", 0.0)),
            "review_count": int(item.get("review_count", 0)),
            "description": str(item.get("description", "")),
            "features": item.get("features", []),
            "image_url": str(item.get("image_url", "")),
            "created_at": item.get("created_at", _now_iso()),
            "updated_at": item.get("updated_at", _now_iso()),
        })
    return [item for item in normalized if item["product_id"]]


def _load_db() -> List[Dict[str, Any]]:
    if LOCAL_DB_FILE.exists():
        try:
            with open(LOCAL_DB_FILE, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            if isinstance(data, list) and data:
                return data
        except Exception:
            pass

    products = _load_seed_products()
    _save_db(products)
    return products


def _save_db(products: List[Dict[str, Any]]) -> None:
    with open(LOCAL_DB_FILE, "w", encoding="utf-8") as handle:
        json.dump(products, handle, indent=2)


PRODUCTS = _load_db()


def _bootstrap_if_needed() -> None:
    global PRODUCTS
    if PRODUCTS:
        return
    PRODUCTS = _load_seed_products()
    _save_db(PRODUCTS)


_bootstrap_if_needed()


def _serialize_product(product: Dict[str, Any]) -> Dict[str, Any]:
    features = product.get("features", [])
    if isinstance(features, str):
        try:
            features = json.loads(features)
        except Exception:
            features = []
    return {
        "product_id": product.get("product_id", ""),
        "title": product.get("title", ""),
        "category": product.get("category", ""),
        "brand": product.get("brand", ""),
        "price": float(product.get("price", 0.0)),
        "rating": float(product.get("rating", 0.0)),
        "review_count": int(product.get("review_count", 0)),
        "description": product.get("description", ""),
        "features": features,
        "image_url": product.get("image_url", ""),
        "created_at": product.get("created_at", _now_iso()),
        "updated_at": product.get("updated_at", _now_iso()),
    }


def _tokenize(text: str) -> List[str]:
    import re
    return [token for token in re.split(r"[^a-z0-9]+", (text or "").lower()) if token]


def _product_text(product: Dict[str, Any]) -> str:
    features = product.get("features", [])
    if isinstance(features, list):
        features_text = " ".join(str(feature) for feature in features)
    else:
        features_text = str(features)
    return " ".join([
        str(product.get("title", "")),
        str(product.get("brand", "")),
        str(product.get("category", "")),
        str(product.get("description", "")),
        features_text,
    ]).lower()


def _normalize_text(text: str) -> str:
    return " ".join(_tokenize(text))


def _get_genai_client():
    global _GENAI_CLIENT
    if _GENAI_CLIENT is not None:
        return _GENAI_CLIENT

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or genai is None:
        return None

    try:
        _GENAI_CLIENT = genai.Client(api_key=api_key)
        return _GENAI_CLIENT
    except Exception:
        return None


def _fetch_image_bytes(image_url: str) -> Optional[bytes]:
    if not image_url:
        return None

    parsed = urlparse(image_url)
    if parsed.path.startswith("/uploads/"):
        local_path = UPLOADS_DIR / Path(parsed.path).name
        if local_path.exists():
            with open(local_path, "rb") as handle:
                return handle.read()

    try:
        response = requests.get(image_url, timeout=10)
        response.raise_for_status()
        return response.content
    except Exception:
        return None


def _infer_image_query(image_url: str) -> str:
    image_bytes = _fetch_image_bytes(image_url)
    if not image_bytes:
        return ""

    client = _get_genai_client()
    if client is None or types is None:
        return ""

    try:
        image = Image.open(io.BytesIO(image_bytes))
        mime_type = {
            "PNG": "image/png",
            "JPEG": "image/jpeg",
            "JPG": "image/jpeg",
            "WEBP": "image/webp",
        }.get((image.format or "").upper(), "image/jpeg")

        result = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                types.Part(text=(
                    "Identify the main product in this e-commerce image. "
                    "Return only a short lowercase query phrase of 2-5 words. "
                    "Examples: mechanical keyboard, wireless headphones, yoga mat."
                )),
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
            ],
            config=types.GenerateContentConfig(temperature=0.0),
        )

        inferred = (result.text or "").strip().lower().replace("\n", " ")
        inferred = inferred.replace('"', "").replace("'", "")
        return inferred[:80]
    except Exception:
        return ""


def _score_product(query: str, product: Dict[str, Any]) -> float:
    query_tokens = _tokenize(query)
    if not query_tokens:
        return 0.0

    text = _product_text(product)
    title = str(product.get("title", "")).lower()
    category = str(product.get("category", "")).lower()
    brand = str(product.get("brand", "")).lower()
    product_id = str(product.get("product_id", "")).lower()
    normalized_query = _normalize_text(query)
    normalized_title = _normalize_text(title)

    if normalized_query and (normalized_query == normalized_title or normalized_query == _normalize_text(product_id)):
        return 1.0

    hits = 0.0
    for token in query_tokens:
        if token in title:
            hits += 1.0
        elif token in category or token in brand:
            hits += 0.8
        elif token in text:
            hits += 0.5

    phrase = 1.0 if normalized_query and normalized_query in text else 0.0
    score = (hits / len(query_tokens)) * 0.7 + phrase * 0.25
    return min(0.99, score)


def _search_products(payload: Dict[str, Any]) -> Dict[str, Any]:
    query = str(payload.get("query", "")).strip()
    image_url = str(payload.get("image_url", "")).strip()
    category = payload.get("category")
    price_min = payload.get("price_min")
    price_max = payload.get("price_max")
    top_k = int(payload.get("top_k", 5))

    effective_query = query
    if image_url:
        inferred_query = _infer_image_query(image_url)
        if inferred_query:
            effective_query = inferred_query

    candidates = [_serialize_product(product) for product in PRODUCTS]
    if category:
        candidates = [product for product in candidates if product.get("category") == category]
    if price_min is not None:
        candidates = [product for product in candidates if float(product.get("price", 0.0)) >= float(price_min)]
    if price_max is not None:
        candidates = [product for product in candidates if float(product.get("price", 0.0)) <= float(price_max)]

    for product in candidates:
        product["similarity_score"] = _score_product(effective_query, product)

    candidates.sort(key=lambda item: item["similarity_score"], reverse=True)
    candidates = candidates[:top_k]

    if not candidates:
        return {
            "query": query,
            "generated_answer": "No products matched your search criteria. Please try with different filters.",
            "results": [],
            "total_results": 0,
        }

    top_titles = [product["title"] for product in candidates[:3]]
    answer = "Based on your query, top matches are: " + ", ".join(top_titles)
    return {
        "query": query,
        "generated_answer": answer,
        "results": candidates,
        "total_results": len(candidates),
    }


def _db_stats() -> Dict[str, Any]:
    total_products = len(PRODUCTS)
    return {
        "total_products_in_db": total_products,
        "total_vectors_in_store": total_products,
        "products_without_embeddings": 0,
        "orphaned_embeddings": 0,
        "sync_status": "healthy",
    }


def _export_products(file_format: str) -> LocalResponse:
    serialized = [_serialize_product(product) for product in PRODUCTS]
    if file_format == "json":
        return LocalResponse(payload=serialized, content=json.dumps(serialized, indent=2).encode("utf-8"))

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "product_id", "title", "category", "brand", "price", "rating",
        "review_count", "description", "features", "image_url",
    ])
    for product in serialized:
        writer.writerow([
            product["product_id"],
            product["title"],
            product["category"],
            product["brand"],
            product["price"],
            product["rating"],
            product["review_count"],
            product["description"],
            json.dumps(product["features"]),
            product["image_url"],
        ])
    return LocalResponse(payload={"ok": True}, content=output.getvalue().encode("utf-8"))


def _resync() -> Dict[str, Any]:
    return {
        "message": "Resync completed",
        "products_resynced": len(PRODUCTS),
        "total_embeddings": len(PRODUCTS),
    }


def _upsert_product(payload: Dict[str, Any], product_id: Optional[str] = None) -> Dict[str, Any]:
    global PRODUCTS
    product_id = product_id or payload.get("product_id") or str(uuid.uuid4())[:8]
    features = payload.get("features", [])
    product = {
        "product_id": product_id,
        "title": str(payload.get("title", "")),
        "category": str(payload.get("category", "")),
        "brand": str(payload.get("brand", "")),
        "price": float(payload.get("price", 0.0)),
        "rating": float(payload.get("rating", 0.0)),
        "review_count": int(payload.get("review_count", 0)),
        "description": str(payload.get("description", "")),
        "features": features,
        "image_url": str(payload.get("image_url", "")),
        "created_at": _now_iso(),
        "updated_at": _now_iso(),
    }
    existing_index = next((i for i, item in enumerate(PRODUCTS) if item.get("product_id") == product_id), None)
    if existing_index is None:
        PRODUCTS.append(product)
    else:
        product["created_at"] = PRODUCTS[existing_index].get("created_at", _now_iso())
        PRODUCTS[existing_index] = product
    _save_db(PRODUCTS)
    return _serialize_product(product)


def _delete_product(product_id: str) -> bool:
    global PRODUCTS
    before = len(PRODUCTS)
    PRODUCTS = [item for item in PRODUCTS if item.get("product_id") != product_id]
    _save_db(PRODUCTS)
    return len(PRODUCTS) != before


def local_request(method: str, endpoint: str, **kwargs) -> LocalResponse:
    """Serve backend-like API calls in-process."""
    parsed = urlparse(endpoint)
    path = parsed.path
    query_params = parse_qs(parsed.query)
    body = kwargs.get("json") or {}

    if method.upper() == "POST" and path == "/products/upload-image":
        files = kwargs.get("files") or {}
        file_tuple = next(iter(files.values()), None)
        if not file_tuple:
            return LocalResponse({"detail": "No file provided"}, status_code=400)

        filename, file_bytes, _mime = file_tuple
        ext = Path(filename).suffix or ".jpg"
        saved_name = f"{uuid.uuid4()}{ext}"
        saved_path = UPLOADS_DIR / saved_name
        with open(saved_path, "wb") as handle:
            handle.write(file_bytes)

        return LocalResponse(
            {
                "filename": saved_name,
                "url": f"/uploads/{saved_name}",
                "full_url": f"file://{saved_path}",
            }
        )

    if method.upper() == "POST" and path == "/search":
        return LocalResponse(_search_products(body))

    if method.upper() == "GET" and path == "/products":
        skip = int(query_params.get("skip", [0])[0])
        limit = int(query_params.get("limit", [10])[0])
        category = query_params.get("category", [None])[0]
        products = [_serialize_product(product) for product in PRODUCTS]
        if category:
            products = [product for product in products if product.get("category") == category]
        products = products[skip:skip + limit]
        return LocalResponse(products)

    if method.upper() == "GET" and path.startswith("/products/"):
        product_id = path.split("/products/", 1)[1]
        for product in PRODUCTS:
            if product.get("product_id") == product_id:
                return LocalResponse(_serialize_product(product))
        return LocalResponse({"detail": "Product not found"}, status_code=404)

    if method.upper() == "POST" and path == "/products":
        return LocalResponse(_serialize_product(_upsert_product(body)), status_code=201)

    if method.upper() == "PUT" and path.startswith("/products/"):
        product_id = path.split("/products/", 1)[1]
        for product in PRODUCTS:
            if product.get("product_id") == product_id:
                updated = product.copy()
                updated.update(body)
                updated["updated_at"] = _now_iso()
                if "features" not in updated:
                    updated["features"] = product.get("features", [])
                _upsert_product(updated, product_id=product_id)
                return LocalResponse(_serialize_product(updated))
        return LocalResponse({"detail": "Product not found"}, status_code=404)

    if method.upper() == "DELETE" and path.startswith("/products/"):
        product_id = path.split("/products/", 1)[1]
        if _delete_product(product_id):
            return LocalResponse({"message": "Product deleted successfully"})
        return LocalResponse({"detail": "Product not found"}, status_code=404)

    if method.upper() == "GET" and path == "/explorer/db-stats":
        return LocalResponse(_db_stats())

    if method.upper() == "GET" and path == "/explorer/products-export":
        file_format = query_params.get("format", ["json"])[0]
        return _export_products(file_format)

    if method.upper() == "POST" and path == "/explorer/resync":
        return LocalResponse(_resync())

    if method.upper() == "GET" and path == "/health":
        return LocalResponse({
            "status": "operational",
            "database": "connected",
            "vector_store": f"connected ({len(PRODUCTS)} embeddings)",
            "mode": "streamlit-only",
        })

    return LocalResponse({"detail": f"Unsupported local endpoint: {method} {path}"}, status_code=404)
