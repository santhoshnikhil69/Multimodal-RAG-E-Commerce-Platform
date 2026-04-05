# Multimodal RAG E-Commerce Platform

A production-grade Retrieval-Augmented Generation (RAG) application combining text and image understanding to provide intelligent product search and management for e-commerce platforms.

## 🎯 Features

- **🔍 Multimodal RAG Search**: Combine text queries with optional images for intelligent product discovery
- **📦 Full CRUD Management**: Add, view, edit, and delete products with automatic embedding synchronization
- **🗄️ Real-time Data Explorer**: Monitor database and vector store with live sync status
- **🤖 AI-Powered Answers**: Gemini-generated summaries and recommendations based on retrieved products
- **📊 Comprehensive Evaluation Suite**: RAGAS-inspired metrics for retrieval, faithfulness, and relevance

## 📋 Tech Stack

### Backend
- **Framework**: FastAPI (Python 3.10+)
- **Database**: SQLite / PostgreSQL
- **Vector Store**: Chroma
- **LLM & Embeddings**: Google Gemini API (text-embedding-004, gemini-1.5-flash)
- **ORM**: SQLAlchemy

### Frontend
- **UI Framework**: Streamlit
- **Data Processing**: Pandas
- **HTTP Client**: Requests

## 📦 Project Structure

```
RAG/
├── backend/
│   ├── main.py                  # FastAPI application with CRUD + RAG endpoints
│   ├── database.py              # SQLAlchemy models and database initialization
│   ├── vector_store.py          # Chroma vector store wrapper
│   ├── ingest.py                # Embedding generation with Google Gemini
│   ├── load_data.py             # Data ingestion pipeline for products.json
│   ├── retriever.py             # RAG retrieval logic and vector search
│   ├── generator.py             # Gemini-powered answer generation and evaluation
│   ├── evals.py                 # Evaluation suite with RAGAS-inspired metrics
│   ├── query_test_results.md    # Test results for 5 predefined queries
│   ├── products.json            # E-commerce product dataset (100 products)
│   └── requirements.txt          # Backend dependencies
│
├── frontend/
│   ├── app.py                   # Streamlit UI with management + explorer + search
│   └── requirements.txt          # Frontend dependencies
│
└── README.md                     # This file
```

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- Google Gemini API Key (free tier available)
- 2GB RAM (minimum)
- Internet connection for API calls

### Setup

#### 1. Clone and Navigate

```bash
cd RAG
```

#### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
.\venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Set environment variable
set GEMINI_API_KEY=your_api_key_here  # Windows
# export GEMINI_API_KEY=your_api_key_here  # Linux/Mac
```

#### 3. Load Data

```bash
# Ingest products.json and generate embeddings
python load_data.py --json products.json
```

Expected output:
```
================================================================================
STARTING DATA INGESTION PIPELINE
================================================================================

[Step 1] Loading products.json...
✓ Loaded 100 products

[Step 2] Validating products...
✓ Validated 100/100 products

[Step 3] Initializing database...
✓ Database initialized

[Step 4] Initializing vector store...
✓ Vector store initialized

[Step 5] Ingesting products and generating embeddings...
...
================================================================================
DATA INGESTION COMPLETE
================================================================================
✓ Products in database: 100
✓ Embeddings in vector store: 100
================================================================================
```

#### 4. Start Backend Server

```bash
python main.py
```

Server runs at: `http://localhost:8000`

Check health: `http://localhost:8000/health`

API docs: `http://localhost:8000/docs` (interactive Swagger UI)

#### 5. Frontend Setup (in separate terminal)

```bash
cd frontend

# Create virtual environment
python -m venv venv
.\venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Run Streamlit app
streamlit run app.py
```

Frontend runs at: `http://localhost:8501`

## 📚 Usage Guide

### 1. RAG Search Interface (`🔍 RAG Search`)

```
1. Enter natural language query in text box
2. Optionally upload product image for multimodal search
3. Apply filters (category, price range)
4. View AI-generated answer and top-5 matching products
```

**Example Queries:**
- "I need noise-cancelling headphones under $100 with good bass"
- "Show me a yoga mat that's thick, non-slip, and eco-friendly"
- "Best rated coffee maker with thermal carafe"
- "Running shoes for flat feet with extra cushioning"
- "Ergonomic desk lamp for long work-from-home sessions"

### 2. Product Management (`📦 Product Management`)

#### Browse
- View all products in grid layout
- Search by keyword
- Sort by price or rating
- Quick edit/delete buttons

#### Add New
- Create new product with all fields
- Validates minimum 3 sentences in description
- Enforces minimum 3 features
- Automatically generates embedding and stores in vector store

#### Edit
- Update any product field
- Automatic re-embedding on text/image changes
- Maintains database-vector store sync

#### Details
- View complete product information
- All metadata visible in one place

### 3. Data Explorer (`📊 Data Explorer`)

#### Database View
- Sortable/filterable table of all products
- Real-time row count
- Export as JSON or CSV

#### Vector Store View
- Shows all indexed embeddings
- Sync status for each product
- Highlights out-of-sync records

#### Actions
- **Resync All**: Re-embed any missing vectors
- **Refresh Stats**: Update sync status

### 4. Settings (`⚙️ Settings`)

- Verify API connection
- View real-time statistics
- About application information

## 🔌 API Endpoints

### Health Check
```
GET /health
```

### CRUD Operations
```
POST   /api/products              # Create product
GET    /api/products              # List all products
GET    /api/products/{id}         # Get product details
PUT    /api/products/{id}         # Update product
DELETE /api/products/{id}         # Delete product
POST   /api/products/upload-image # Upload image file
```

### RAG Search
```
POST /api/search
Body: {
    "query": "user query",
    "image_url": null,
    "category": null,
    "price_min": 0,
    "price_max": 500,
    "top_k": 5
}
```

### Data Explorer
```
GET  /api/explorer/db-stats           # Database statistics
GET  /api/explorer/products-export    # Export products (JSON/CSV)
POST /api/explorer/resync             # Resync missing embeddings
```

## 📊 Running Evaluations

```bash
python evals.py
```

Generates:
- `eval_report.md` - Formatted evaluation report
- `eval_results.json` - Detailed metrics and results

## 📈 Evaluation Metrics

### Retrieval Precision
- Measures relevance of top-5 retrieved products
- Formula: (Relevant products in top-5) / (Total products retrieved)
- Target: > 80%

### Mean Reciprocal Rank (MRR)
- Ranks first relevant product in results
- Formula: 1 / (position of first relevant product)
- Target: > 60%

### Faithfulness
- Evaluates answer grounding in retrieved products
- Uses Gemini API for evaluation
- Range: 0-1 (higher is better)
- Target: > 0.80

### Relevance
- Evaluates answer addresses user query
- Uses Gemini API for evaluation
- Range: 0-1 (higher is better)
- Target: > 0.85

### Embedding Quality
- Average similarity score of retrieved results
- Range: 0-1 (higher is better)
- Target: > 0.70

## 🗂️ Dataset Details

### Product Categories (10 total)
1. Wireless Headphones
2. Mechanical Keyboards
3. Running Shoes
4. Skincare Serums
5. Protein Supplements
6. Laptop Bags
7. Smart Watches
8. Yoga Mats
9. Coffee Makers
10. Desk Lamps

### Product Fields
- `product_id` - Unique identifier
- `title` - Product name
- `category` - One of 10 categories
- `brand` - Brand name
- `price` - USD float value
- `rating` - 0-5.0 float
- `review_count` - Integer count
- `description` - 3+ sentences
- `features` - List of 3+ features
- `image_url` - Direct image link

## 🛠️ Troubleshooting

### API Key Issues
```bash
# Verify key is set
echo %GEMINI_API_KEY%  # Windows
echo $GEMINI_API_KEY   # Linux/Mac

# Get free Gemini API key:
# https://makersuite.google.com/app/apikey
```

### Database Issues
```bash
# Reset database (deletes all data)
rm products.db
python load_data.py --json products.json
```

### Vector Store Issues
```bash
# Reset vector store
rm -rf chroma_data
python load_data.py --json products.json
```

### Connection Issues
```bash
# Verify backend is running
curl http://localhost:8000/health

# Check port availability
netstat -ano | findstr :8000  # Windows
lsof -i :8000  # Linux/Mac
```

## 📝 License

MIT License - See LICENSE file for details

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. Create a feature branch
2. Make your changes
3. Test thoroughly
4. Submit a pull request

## 📞 Support

For issues or questions:
1. Check troubleshooting section above
2. Review API documentation at `/docs`
3. Check Streamlit logs for errors
4. Verify environment variables are set

## 🚀 Production Deployment

### Backend (FastAPI)
```bash
# Using Gunicorn
pip install gunicorn
gunicorn -w 4 -b 0.0.0.0:8000 main:app

# Or using Docker
docker build -t rag-backend .
docker run -p 8000:8000 rag-backend
```

### Frontend (Streamlit)
```bash
# Deploy to Streamlit Cloud
# https://streamlit.io/cloud

# Or self-host with Nginx
# Configure reverse proxy to http://localhost:8501
```

### Environment Variables
```
GEMINI_API_KEY=your_key_here
DATABASE_URL=postgresql://user:pass@host/db
CHROMA_PERSIST_DIR=/data/chroma_data
```

## 📚 References

- [FastAPI Docs](https://fastapi.tiangolo.com/)
- [Streamlit Docs](https://docs.streamlit.io/)
- [Chroma Docs](https://docs.trychroma.com/)
- [Google Gemini API](https://ai.google.dev/)
- [SQLAlchemy Docs](https://docs.sqlalchemy.org/)

---

**Version:** 1.0.0  
**Last Updated:** 2026-04-05  
**Maintained By:** RAG Development Team
