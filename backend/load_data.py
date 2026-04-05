"""Data loading script to seed the database and vector store with products."""

import json
import sys
from typing import List, Dict
from database import init_db, get_session, Product
from vector_store import VectorStore
from ingest import generate_multimodal_embedding
from datetime import datetime

def load_products_json(filepath: str) -> List[Dict]:
    """Load products from JSON file."""
    import os
    
    # If file doesn't exist in current path, try ../dataset/
    if not os.path.exists(filepath):
        alternate_path = os.path.join(os.path.dirname(__file__), '..', 'dataset', os.path.basename(filepath))
        if os.path.exists(alternate_path):
            filepath = alternate_path
            print(f"Using dataset from: {filepath}")
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Handle both list and dict formats
        if isinstance(data, dict) and "products" in data:
            return data["products"]
        elif isinstance(data, list):
            return data
        else:
            raise ValueError("Invalid JSON format: expected list or dict with 'products' key")
    except FileNotFoundError:
        print(f"Error: products.json not found at {filepath}")
        print(f"Please ensure products.json is in the same directory as load_data.py or in ../dataset/")
        sys.exit(1)
    except Exception as e:
        print(f"Error loading JSON: {e}")
        sys.exit(1)


def validate_product(product: Dict) -> bool:
    """Validate that all required fields are present and non-null."""
    required_fields = [
        "product_id", "title", "category", "brand", "price",
        "rating", "review_count", "description", "features", "image_url"
    ]
    
    for field in required_fields:
        if field not in product or product[field] is None:
            print(f"Missing field '{field}' in product: {product.get('product_id', 'unknown')}")
            return False
    
    # Validate description is at least 3 sentences
    description = product.get("description", "")
    if len(description.split(".")) < 3:
        print(f"Description too short for {product.get('product_id')}: must have at least 3 sentences")
        return False
    
    # Validate at least 3 features
    features = product.get("features", [])
    if isinstance(features, str):
        features = json.loads(features) if features else []
    
    if len(features) < 3:
        print(f"Insufficient features for {product.get('product_id')}: need at least 3, got {len(features)}")
        return False
    
    return True


def load_data(products_json_path: str = "products.json"):
    """
    Main data loading function.
    
    1. Parse products.json
    2. Validate all products
    3. Create database records
    4. Generate multimodal embeddings
    5. Store in vector store
    """
    print("=" * 80)
    print("STARTING DATA INGESTION PIPELINE")
    print("=" * 80)
    
    # Step 1: Load JSON
    print("\n[Step 1] Loading products.json...")
    products = load_products_json(products_json_path)
    print(f"✓ Loaded {len(products)} products")
    
    # Step 2: Validate products
    print("\n[Step 2] Validating products...")
    valid_products = []
    for product in products:
        if validate_product(product):
            valid_products.append(product)
    
    print(f"✓ Validated {len(valid_products)}/{len(products)} products")
    
    if not valid_products:
        print("ERROR: No valid products to load")
        sys.exit(1)
    
    # Step 3: Initialize database
    print("\n[Step 3] Initializing database...")
    init_db()
    db = get_session()
    print("✓ Database initialized")
    
    # Step 4: Initialize vector store
    print("\n[Step 4] Initializing vector store...")
    vector_store = VectorStore(persist_dir="./chroma_data")
    print("✓ Vector store initialized")
    
    # Step 5: Insert products and generate embeddings
    print("\n[Step 5] Ingesting products and generating embeddings...")
    
    successful_count = 0
    for i, product in enumerate(valid_products):
        try:
            # Ensure features is a list
            features = product.get("features", [])
            if isinstance(features, str):
                features = json.loads(features) if features else []
            
            print(f"\n  [{i+1}/{len(valid_products)}] Processing: {product['title']}")
            
            # Generate multimodal embedding
            print(f"    - Generating embedding...", end=" ", flush=True)
            embedding = generate_multimodal_embedding(
                product_id=product["product_id"],
                title=product["title"],
                description=product["description"],
                features=features,
                image_url=product["image_url"],
            )
            print("✓")
            
            # Insert into database
            print(f"    - Inserting into database...", end=" ", flush=True)
            db_product = Product(
                product_id=product["product_id"],
                title=product["title"],
                category=product["category"],
                brand=product["brand"],
                price=float(product["price"]),
                rating=float(product["rating"]),
                review_count=int(product["review_count"]),
                description=product["description"],
                features=json.dumps(features),
                image_url=product["image_url"],
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.add(db_product)
            db.commit()
            print("✓")
            
            # Store in vector store
            print(f"    - Storing in vector store...", end=" ", flush=True)
            vector_store.add_or_update_embedding(
                product_id=product["product_id"],
                embedding=embedding,
                metadata={
                    "title": product["title"],
                    "category": product["category"],
                    "brand": product["brand"],
                    "price": float(product["price"]),
                    "rating": float(product["rating"]),
                    "image_url": product["image_url"],
                },
            )
            print("✓")
            
            successful_count += 1
            
        except Exception as e:
            print(f"✗\n    ERROR: {e}")
            continue
    
    db.close()
    
    # Step 6: Summary
    print("\n" + "=" * 80)
    print("DATA INGESTION COMPLETE")
    print("=" * 80)
    print(f"✓ Products in database: {successful_count}")
    print(f"✓ Embeddings in vector store: {vector_store.get_count()}")
    print("=" * 80)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Load products data and generate embeddings")
    parser.add_argument(
        "--json",
        type=str,
        default="products.json",
        help="Path to products.json file"
    )
    
    args = parser.parse_args()
    load_data(args.json)
