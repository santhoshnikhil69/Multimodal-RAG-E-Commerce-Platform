"""FastAPI application with CRUD endpoints and RAG search."""

from fastapi import FastAPI, HTTPException, Depends, UploadFile, File, Query
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy.orm import Session
from database import get_db, init_db, Product, SessionLocal
from vector_store import VectorStore
from retriever import RAGRetriever
from generator import RAGGenerator
from ingest import generate_multimodal_embedding
from typing import List, Optional
import json
import os
from datetime import datetime
import uuid

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    print("✓ Database initialized")
    print(f"✓ Vector store ready with {vector_store.get_count()} embeddings")
    yield


# Initialize FastAPI app
app = FastAPI(
    title="Multimodal RAG API",
    description="Production-grade multimodal RAG for e-commerce products",
    version="1.0.0",
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services
vector_store = VectorStore()
retriever = RAGRetriever()
generator = RAGGenerator()

# Create upload directory for images
os.makedirs("./uploads", exist_ok=True)


# ============================================================================
# PYDANTIC MODELS
# ============================================================================

class ProductCreate(BaseModel):
    """Model for creating a new product."""
    
    product_id: Optional[str] = None
    title: str
    category: str
    brand: str
    price: float
    rating: float
    review_count: int
    description: str
    features: List[str]
    image_url: str


class ProductUpdate(BaseModel):
    """Model for updating a product."""
    
    title: Optional[str] = None
    category: Optional[str] = None
    brand: Optional[str] = None
    price: Optional[float] = None
    rating: Optional[float] = None
    review_count: Optional[int] = None
    description: Optional[str] = None
    features: Optional[List[str]] = None
    image_url: Optional[str] = None


class ProductResponse(BaseModel):
    """Model for product response."""

    model_config = ConfigDict(from_attributes=True)
    
    product_id: str
    title: str
    category: str
    brand: str
    price: float
    rating: float
    review_count: int
    description: str
    features: List[str]
    image_url: str
    created_at: datetime
    updated_at: datetime

    @field_validator("features", mode="before")
    @classmethod
    def parse_features(cls, value):
        if isinstance(value, str):
            try:
                parsed = json.loads(value)
                if isinstance(parsed, list):
                    return parsed
            except Exception:
                return []
        return value
    
class RAGSearchQuery(BaseModel):
    """Model for RAG search query."""
    
    query: str
    image_url: Optional[str] = None
    category: Optional[str] = None
    price_min: Optional[float] = None
    price_max: Optional[float] = None
    top_k: int = 5


class SearchProductResponse(ProductResponse):
    """Product result enriched with semantic match score."""

    similarity_score: float = 0.0


class RAGSearchResponse(BaseModel):
    """Model for RAG search response."""
    
    query: str
    generated_answer: str
    results: List[SearchProductResponse]
    total_results: int


# ============================================================================
# HEALTH CHECK
# ============================================================================

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "operational",
        "database": "connected",
        "vector_store": f"connected ({vector_store.get_count()} embeddings)",
    }


# ============================================================================
# CRUD ENDPOINTS - CREATE
# ============================================================================

@app.post("/api/products", response_model=ProductResponse, status_code=201)
async def create_product(
    product: ProductCreate,
    db: Session = Depends(get_db)
):
    """Create a new product and generate embedding."""
    try:
        # Generate product ID if not provided
        product_id = product.product_id or str(uuid.uuid4())[:8]
        
        # Check if product already exists
        existing = db.query(Product).filter(Product.product_id == product_id).first()
        if existing:
            raise HTTPException(status_code=400, detail="Product ID already exists")
        
        # Generate embedding
        embedding = generate_multimodal_embedding(
            product_id=product_id,
            title=product.title,
            description=product.description,
            features=product.features,
            image_url=product.image_url,
        )
        
        # Create database record
        db_product = Product(
            product_id=product_id,
            title=product.title,
            category=product.category,
            brand=product.brand,
            price=product.price,
            rating=product.rating,
            review_count=product.review_count,
            description=product.description,
            features=json.dumps(product.features),
            image_url=product.image_url,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(db_product)
        db.commit()
        db.refresh(db_product)
        
        # Store in vector store
        vector_store.add_or_update_embedding(
            product_id=product_id,
            embedding=embedding,
            metadata={
                "title": product.title,
                "category": product.category,
                "brand": product.brand,
                "price": product.price,
                "rating": product.rating,
                "image_url": product.image_url,
            },
        )
        
        return db_product
    
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error creating product: {str(e)}")


@app.post("/api/products/upload-image")
async def upload_image(file: UploadFile = File(...)):
    """Upload product image and return URL."""
    try:
        # Generate unique filename
        ext = file.filename.split(".")[-1]
        filename = f"{uuid.uuid4()}.{ext}"
        filepath = f"./uploads/{filename}"
        
        # Save file
        with open(filepath, "wb") as f:
            content = await file.read()
            f.write(content)
        
        return {
            "filename": filename,
            "url": f"/uploads/{filename}",
            "full_url": f"file://{os.path.abspath(filepath)}"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error uploading image: {str(e)}")


# ============================================================================
# CRUD ENDPOINTS - READ
# ============================================================================

@app.get("/api/products", response_model=List[ProductResponse])
async def list_products(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=1000),
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """List all products with optional filtering."""
    query = db.query(Product)
    
    if category:
        query = query.filter(Product.category == category)
    
    products = query.offset(skip).limit(limit).all()
    return products


@app.get("/api/products/{product_id}", response_model=ProductResponse)
async def get_product(product_id: str, db: Session = Depends(get_db)):
    """Get a specific product by ID."""
    product = db.query(Product).filter(Product.product_id == product_id).first()
    
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    return product


@app.get("/api/products/stats/count")
async def get_product_count(db: Session = Depends(get_db)):
    """Get total product count."""
    count = db.query(Product).count()
    return {"total_products": count, "embeddings_in_vector_store": vector_store.get_count()}


# ============================================================================
# CRUD ENDPOINTS - UPDATE
# ============================================================================

@app.put("/api/products/{product_id}", response_model=ProductResponse)
async def update_product(
    product_id: str,
    product_update: ProductUpdate,
    db: Session = Depends(get_db)
):
    """Update a product and re-embed if needed."""
    try:
        db_product = db.query(Product).filter(Product.product_id == product_id).first()
        
        if not db_product:
            raise HTTPException(status_code=404, detail="Product not found")
        
        # Track what changed
        embedding_needs_update = False
        
        # Update fields
        update_data = product_update.dict(exclude_unset=True)
        
        if "title" in update_data and update_data["title"]:
            db_product.title = update_data["title"]
            embedding_needs_update = True
        
        if "category" in update_data and update_data["category"]:
            db_product.category = update_data["category"]
            embedding_needs_update = True
        
        if "brand" in update_data and update_data["brand"]:
            db_product.brand = update_data["brand"]
        
        if "price" in update_data and update_data["price"] is not None:
            db_product.price = update_data["price"]
        
        if "rating" in update_data and update_data["rating"] is not None:
            db_product.rating = update_data["rating"]
        
        if "review_count" in update_data and update_data["review_count"] is not None:
            db_product.review_count = update_data["review_count"]
        
        if "description" in update_data and update_data["description"]:
            db_product.description = update_data["description"]
            embedding_needs_update = True
        
        if "features" in update_data and update_data["features"]:
            db_product.features = json.dumps(update_data["features"])
            embedding_needs_update = True
        
        if "image_url" in update_data and update_data["image_url"]:
            db_product.image_url = update_data["image_url"]
            embedding_needs_update = True
        
        db_product.updated_at = datetime.utcnow()
        
        # Re-embed if text or image changed
        if embedding_needs_update:
            features = json.loads(db_product.features) if db_product.features else []
            embedding = generate_multimodal_embedding(
                product_id=product_id,
                title=db_product.title,
                description=db_product.description,
                features=features,
                image_url=db_product.image_url,
            )
            
            vector_store.add_or_update_embedding(
                product_id=product_id,
                embedding=embedding,
                metadata={
                    "title": db_product.title,
                    "category": db_product.category,
                    "brand": db_product.brand,
                    "price": db_product.price,
                    "rating": db_product.rating,
                    "image_url": db_product.image_url,
                },
            )
        
        db.commit()
        db.refresh(db_product)
        return db_product
    
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error updating product: {str(e)}")


# ============================================================================
# CRUD ENDPOINTS - DELETE
# ============================================================================

@app.delete("/api/products/{product_id}")
async def delete_product(product_id: str, db: Session = Depends(get_db)):
    """Delete a product from database and vector store."""
    try:
        db_product = db.query(Product).filter(Product.product_id == product_id).first()
        
        if not db_product:
            raise HTTPException(status_code=404, detail="Product not found")
        
        db.delete(db_product)
        db.commit()
        
        # Delete from vector store
        vector_store.delete_embedding(product_id)
        
        return {"message": "Product deleted successfully"}
    
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error deleting product: {str(e)}")


# ============================================================================
# RAG ENDPOINTS
# ============================================================================

@app.post("/api/search", response_model=RAGSearchResponse)
async def rag_search(query: RAGSearchQuery):
    """Search for products using RAG pipeline."""
    try:
        # Step 1: Retrieve relevant products
        results = retriever.search(
            query_text=query.query,
            query_image_url=query.image_url,
            top_k=query.top_k,
            category_filter=query.category,
            price_min=query.price_min,
            price_max=query.price_max,
        )
        
        if not results:
            return RAGSearchResponse(
                query=query.query,
                generated_answer="No products matched your search criteria. Please try with different filters.",
                results=[],
                total_results=0,
            )
        
        # Step 2: Generate answer using Gemini
        generated_answer = generator.generate_answer(query.query, results)
        
        # Convert to response models
        product_responses = [
            SearchProductResponse(
                product_id=r["product_id"],
                title=r["title"],
                category=r["category"],
                brand=r["brand"],
                price=r["price"],
                rating=r["rating"],
                review_count=r["review_count"],
                description=r["description"],
                features=r["features"],
                image_url=r["image_url"],
                similarity_score=r.get("similarity_score", 0.0),
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            for r in results
        ]
        
        return RAGSearchResponse(
            query=query.query,
            generated_answer=generated_answer,
            results=product_responses,
            total_results=len(results),
        )
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error searching: {str(e)}")


# ============================================================================
# DATA EXPLORER ENDPOINTS
# ============================================================================

@app.get("/api/explorer/db-stats")
async def get_db_stats(db: Session = Depends(get_db)):
    """Get database statistics."""
    total_products = db.query(Product).count()
    total_vectors = vector_store.get_count()
    
    # Find out-of-sync products
    all_product_ids = set(p[0] for p in db.query(Product.product_id).all())
    all_vector_ids = set(
        v["product_id"] for v in vector_store.get_all_embeddings()
    )
    
    missing_vectors = all_product_ids - all_vector_ids
    orphaned_vectors = all_vector_ids - all_product_ids
    
    return {
        "total_products_in_db": total_products,
        "total_vectors_in_store": total_vectors,
        "products_without_embeddings": len(missing_vectors),
        "orphaned_embeddings": len(orphaned_vectors),
        "sync_status": "healthy" if missing_vectors == set() else "out_of_sync",
    }


@app.get("/api/explorer/products-export")
async def export_products(
    format: str = Query("json", pattern="^(json|csv)$"),
    db: Session = Depends(get_db)
):
    """Export all products as JSON or CSV."""
    products = db.query(Product).all()
    
    if format == "json":
        data = []
        for p in products:
            data.append({
                "product_id": p.product_id,
                "title": p.title,
                "category": p.category,
                "brand": p.brand,
                "price": p.price,
                "rating": p.rating,
                "review_count": p.review_count,
                "description": p.description,
                "features": json.loads(p.features),
                "image_url": p.image_url,
            })
        
        filename = "products_export.json"
        filepath = f"./exports/{filename}"
        os.makedirs("./exports", exist_ok=True)
        
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2)
        
        return FileResponse(filepath, filename=filename)
    
    elif format == "csv":
        import csv
        filename = "products_export.csv"
        filepath = f"./exports/{filename}"
        os.makedirs("./exports", exist_ok=True)
        
        with open(filepath, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "product_id", "title", "category", "brand", "price", "rating",
                "review_count", "description", "features", "image_url"
            ])
            
            for p in products:
                writer.writerow([
                    p.product_id,
                    p.title,
                    p.category,
                    p.brand,
                    p.price,
                    p.rating,
                    p.review_count,
                    p.description,
                    p.features,
                    p.image_url,
                ])
        
        return FileResponse(filepath, filename=filename)


@app.post("/api/explorer/resync")
async def resync_embeddings(db: Session = Depends(get_db)):
    """Re-embed any missing vectors."""
    try:
        all_products = db.query(Product).all()
        resynced_count = 0
        
        for product in all_products:
            features = json.loads(product.features) if product.features else []
            
            embedding = generate_multimodal_embedding(
                product_id=product.product_id,
                title=product.title,
                description=product.description,
                features=features,
                image_url=product.image_url,
            )
            
            vector_store.add_or_update_embedding(
                product_id=product.product_id,
                embedding=embedding,
                metadata={
                    "title": product.title,
                    "category": product.category,
                    "brand": product.brand,
                    "price": product.price,
                    "rating": product.rating,
                    "image_url": product.image_url,
                },
            )
            
            resynced_count += 1
        
        return {
            "message": "Resync completed",
            "products_resynced": resynced_count,
            "total_embeddings": vector_store.get_count(),
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error resyncing: {str(e)}")


# ============================================================================
# STATIC FILES
# ============================================================================

app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
