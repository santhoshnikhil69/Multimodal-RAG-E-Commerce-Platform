"""In-process backend adapter for Streamlit-only deployment."""

import csv
import io
import importlib
import json
import os
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse


FRONTEND_DIR = Path(__file__).resolve().parent
REPO_ROOT = FRONTEND_DIR.parent
BACKEND_DIR = REPO_ROOT / "backend"
UPLOADS_DIR = BACKEND_DIR / "uploads"
EXPORTS_DIR = BACKEND_DIR / "exports"
CHROMA_DIR = BACKEND_DIR / "chroma_data"
DATASET_FILE = REPO_ROOT / "dataset" / "products.json"

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
CHROMA_DIR.mkdir(parents=True, exist_ok=True)

# Ensure backend modules are importable when running only Streamlit.
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("DATABASE_URL", f"sqlite:///{(BACKEND_DIR / 'products.db').as_posix()}")

database_mod = importlib.import_module("database")
generator_mod = importlib.import_module("generator")
ingest_mod = importlib.import_module("ingest")
retriever_mod = importlib.import_module("retriever")
vector_store_mod = importlib.import_module("vector_store")

Product = database_mod.Product
get_session = database_mod.get_session
init_db = database_mod.init_db
RAGGenerator = generator_mod.RAGGenerator
generate_multimodal_embedding = ingest_mod.generate_multimodal_embedding
RAGRetriever = retriever_mod.RAGRetriever
VectorStore = vector_store_mod.VectorStore


init_db()
VECTOR_STORE = VectorStore(persist_dir=str(CHROMA_DIR))
GENERATOR = RAGGenerator()


def _bootstrap_products_if_empty() -> None:
    """Load seed products into local DB on first run in Streamlit Cloud."""
    db = get_session()
    try:
        if db.query(Product).count() > 0:
            return

        if not DATASET_FILE.exists():
            return

        with open(DATASET_FILE, "r", encoding="utf-8") as handle:
            rows = json.load(handle)

        if not isinstance(rows, list):
            return

        zero_embedding = [0.0] * 768
        inserted = 0
        for row in rows:
            if not isinstance(row, dict):
                continue

            product_id = str(row.get("product_id", "")).strip()
            if not product_id:
                continue

            product = Product(
                product_id=product_id,
                title=str(row.get("title", "")),
                category=str(row.get("category", "")),
                brand=str(row.get("brand", "")),
                price=float(row.get("price", 0.0)),
                rating=float(row.get("rating", 0.0)),
                review_count=int(row.get("review_count", 0)),
                description=str(row.get("description", "")),
                features=json.dumps(row.get("features", [])),
                image_url=str(row.get("image_url", "")),
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.add(product)
            inserted += 1

        db.commit()

        # Seed vector store with placeholders; text retrieval still works via lexical scoring.
        all_products = db.query(Product).all()
        for product in all_products:
            VECTOR_STORE.add_or_update_embedding(product.product_id, zero_embedding, _vector_metadata(product))

        print(f"Bootstrapped {inserted} products into local Streamlit DB")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


_bootstrap_products_if_empty()


@dataclass
class LocalResponse:
    """Small requests-like response object for Streamlit app compatibility."""

    payload: Optional[Any] = None
    status_code: int = 200
    content: bytes = b""

    def json(self):
        return self.payload


def _parse_features(raw: str):
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return parsed
    except Exception:
        pass
    return []


def _serialize_product(product: Product) -> Dict[str, Any]:
    return {
        "product_id": product.product_id,
        "title": product.title,
        "category": product.category,
        "brand": product.brand,
        "price": float(product.price),
        "rating": float(product.rating),
        "review_count": int(product.review_count),
        "description": product.description,
        "features": _parse_features(product.features),
        "image_url": product.image_url,
        "created_at": product.created_at.isoformat() if product.created_at else datetime.utcnow().isoformat(),
        "updated_at": product.updated_at.isoformat() if product.updated_at else datetime.utcnow().isoformat(),
    }


def _vector_metadata(product: Product) -> Dict[str, Any]:
    return {
        "title": product.title,
        "category": product.category,
        "brand": product.brand,
        "price": float(product.price),
        "rating": float(product.rating),
        "image_url": product.image_url,
    }


def _search_products(payload: Dict[str, Any]) -> Dict[str, Any]:
    retriever = RAGRetriever()
    retriever.vector_store = VECTOR_STORE

    try:
        results = retriever.search(
            query_text=payload.get("query", ""),
            query_image_url=payload.get("image_url"),
            top_k=int(payload.get("top_k", 5)),
            category_filter=payload.get("category"),
            price_min=payload.get("price_min"),
            price_max=payload.get("price_max"),
        )
    finally:
        try:
            retriever.db.close()
        except Exception:
            pass

    query = payload.get("query", "")
    if not results:
        return {
            "query": query,
            "generated_answer": "No products matched your search criteria. Please try with different filters.",
            "results": [],
            "total_results": 0,
        }

    answer = GENERATOR.generate_answer(query, results)
    return {
        "query": query,
        "generated_answer": answer,
        "results": results,
        "total_results": len(results),
    }


def _export_products(file_format: str) -> LocalResponse:
    db = get_session()
    try:
        products = db.query(Product).all()

        if file_format == "json":
            data = []
            for product in products:
                item = _serialize_product(product)
                item["features"] = item["features"]
                data.append(item)
            return LocalResponse(payload=data, content=json.dumps(data, indent=2).encode("utf-8"))

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "product_id", "title", "category", "brand", "price", "rating",
            "review_count", "description", "features", "image_url",
        ])
        for product in products:
            writer.writerow([
                product.product_id,
                product.title,
                product.category,
                product.brand,
                product.price,
                product.rating,
                product.review_count,
                product.description,
                product.features,
                product.image_url,
            ])

        return LocalResponse(payload={"ok": True}, content=output.getvalue().encode("utf-8"))
    finally:
        db.close()


def _db_stats() -> Dict[str, Any]:
    db = get_session()
    try:
        total_products = db.query(Product).count()
        total_vectors = VECTOR_STORE.get_count()
        all_product_ids = set(p[0] for p in db.query(Product.product_id).all())
        all_vector_ids = set(v["product_id"] for v in VECTOR_STORE.get_all_embeddings())

        missing_vectors = all_product_ids - all_vector_ids
        orphaned_vectors = all_vector_ids - all_product_ids

        return {
            "total_products_in_db": total_products,
            "total_vectors_in_store": total_vectors,
            "products_without_embeddings": len(missing_vectors),
            "orphaned_embeddings": len(orphaned_vectors),
            "sync_status": "healthy" if not missing_vectors else "out_of_sync",
        }
    finally:
        db.close()


def _resync() -> Dict[str, Any]:
    db = get_session()
    try:
        all_products = db.query(Product).all()
        count = 0
        for product in all_products:
            features = _parse_features(product.features)
            embedding = generate_multimodal_embedding(
                product_id=product.product_id,
                title=product.title,
                description=product.description,
                features=features,
                image_url=product.image_url,
            )
            VECTOR_STORE.add_or_update_embedding(product.product_id, embedding, _vector_metadata(product))
            count += 1

        return {
            "message": "Resync completed",
            "products_resynced": count,
            "total_embeddings": VECTOR_STORE.get_count(),
        }
    finally:
        db.close()


def local_request(method: str, endpoint: str, **kwargs) -> LocalResponse:
    """Serve backend-like API calls in-process."""
    parsed = urlparse(endpoint)
    path = parsed.path
    query_params = parse_qs(parsed.query)
    body = kwargs.get("json") or {}

    db = None
    try:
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
            db = get_session()
            skip = int(query_params.get("skip", [0])[0])
            limit = int(query_params.get("limit", [10])[0])
            category = query_params.get("category", [None])[0]

            query = db.query(Product)
            if category:
                query = query.filter(Product.category == category)

            products = query.offset(skip).limit(limit).all()
            return LocalResponse([_serialize_product(product) for product in products])

        if method.upper() == "GET" and path.startswith("/products/"):
            db = get_session()
            product_id = path.split("/products/", 1)[1]
            product = db.query(Product).filter(Product.product_id == product_id).first()
            if not product:
                return LocalResponse({"detail": "Product not found"}, status_code=404)
            return LocalResponse(_serialize_product(product))

        if method.upper() == "POST" and path == "/products":
            db = get_session()
            payload = body
            product_id = payload.get("product_id") or str(uuid.uuid4())[:8]

            existing = db.query(Product).filter(Product.product_id == product_id).first()
            if existing:
                return LocalResponse({"detail": "Product ID already exists"}, status_code=400)

            features = payload.get("features", [])
            embedding = generate_multimodal_embedding(
                product_id=product_id,
                title=payload.get("title", ""),
                description=payload.get("description", ""),
                features=features,
                image_url=payload.get("image_url", ""),
            )

            db_product = Product(
                product_id=product_id,
                title=payload.get("title", ""),
                category=payload.get("category", ""),
                brand=payload.get("brand", ""),
                price=float(payload.get("price", 0.0)),
                rating=float(payload.get("rating", 0.0)),
                review_count=int(payload.get("review_count", 0)),
                description=payload.get("description", ""),
                features=json.dumps(features),
                image_url=payload.get("image_url", ""),
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.add(db_product)
            db.commit()
            db.refresh(db_product)

            VECTOR_STORE.add_or_update_embedding(db_product.product_id, embedding, _vector_metadata(db_product))
            return LocalResponse(_serialize_product(db_product), status_code=201)

        if method.upper() == "PUT" and path.startswith("/products/"):
            db = get_session()
            product_id = path.split("/products/", 1)[1]
            product = db.query(Product).filter(Product.product_id == product_id).first()
            if not product:
                return LocalResponse({"detail": "Product not found"}, status_code=404)

            update_data = body
            for field in ["title", "category", "brand", "description", "image_url"]:
                if field in update_data and update_data[field] is not None:
                    setattr(product, field, update_data[field])
            for field in ["price", "rating"]:
                if field in update_data and update_data[field] is not None:
                    setattr(product, field, float(update_data[field]))
            if "review_count" in update_data and update_data["review_count"] is not None:
                product.review_count = int(update_data["review_count"])
            if "features" in update_data and update_data["features"] is not None:
                product.features = json.dumps(update_data["features"])

            product.updated_at = datetime.utcnow()

            features = _parse_features(product.features)
            embedding = generate_multimodal_embedding(
                product_id=product.product_id,
                title=product.title,
                description=product.description,
                features=features,
                image_url=product.image_url,
            )

            db.commit()
            db.refresh(product)
            VECTOR_STORE.add_or_update_embedding(product.product_id, embedding, _vector_metadata(product))
            return LocalResponse(_serialize_product(product))

        if method.upper() == "DELETE" and path.startswith("/products/"):
            db = get_session()
            product_id = path.split("/products/", 1)[1]
            product = db.query(Product).filter(Product.product_id == product_id).first()
            if not product:
                return LocalResponse({"detail": "Product not found"}, status_code=404)

            db.delete(product)
            db.commit()
            VECTOR_STORE.delete_embedding(product_id)
            return LocalResponse({"message": "Product deleted successfully"})

        if method.upper() == "GET" and path == "/explorer/db-stats":
            return LocalResponse(_db_stats())

        if method.upper() == "GET" and path == "/explorer/products-export":
            file_format = query_params.get("format", ["json"])[0]
            return _export_products(file_format)

        if method.upper() == "POST" and path == "/explorer/resync":
            return LocalResponse(_resync())

        if method.upper() == "GET" and path == "/health":
            return LocalResponse(
                {
                    "status": "operational",
                    "database": "connected",
                    "vector_store": f"connected ({VECTOR_STORE.get_count()} embeddings)",
                    "mode": "streamlit-only",
                }
            )

        return LocalResponse({"detail": f"Unsupported local endpoint: {method} {path}"}, status_code=404)
    finally:
        if db is not None:
            db.close()
