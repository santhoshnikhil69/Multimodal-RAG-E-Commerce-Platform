# Quick Start Guide

Get the Multimodal RAG platform running in **5 minutes**.

---

## Prerequisites

- Python 3.10+ installed
- Gemini API key (get free at https://makersuite.google.com/app/apikey)
- ~1GB free storage

---

## Option 1: Local Setup (Fastest)

### 1️⃣ Get API Key
```bash
# Visit https://makersuite.google.com/app/apikey
# Copy your key and keep it ready
```

### 2️⃣ Setup Backend

```bash
# Navigate to backend
cd RAG/backend

# Create virtual environment
python -m venv venv

# Activate it
Windows:  .\venv\Scripts\activate
Mac/Linux: source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set API key
Windows:  set GEMINI_API_KEY=your_api_key_here
Mac/Linux: export GEMINI_API_KEY=your_api_key_here

# Load data
python load_data.py

# Start server
python main.py
```

**Expected output:**
```
INFO:     Uvicorn running on http://0.0.0.0:8000
INFO:     Application startup complete
```

### 3️⃣ Setup Frontend (New Terminal)

```bash
# Navigate to frontend
cd RAG/frontend

# Create and activate environment
python -m venv venv
Windows:  .\venv\Scripts\activate
Mac/Linux: source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run Streamlit
streamlit run app.py
```

**Browser opens automatically at:** http://localhost:8501

### ✅ Done! Your RAG System is Running

---

## Option 2: Docker Setup (Easiest)

```bash
# Set API key in terminal
Windows:  set GEMINI_API_KEY=your_api_key_here
Mac/Linux: export GEMINI_API_KEY=your_api_key_here

# Start everything
docker-compose up --build

# Wait 2-3 minutes for first run
```

**Access:**
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Frontend UI: http://localhost:8501

---

## 🎯 Try It Out

### Test RAG Search
1. Open http://localhost:8501
2. Click "🔍 RAG Search" tab
3. Type: "noise-cancelling headphones under 100"
4. Click "Search"
5. See AI answer + matching products!

### Add a Product
1. Click "📦 Product Management" tab
2. Click "➕ Add New" tab
3. Fill in product details
4. Click "Create Product"
5. See it appear in database!

### Explore Data
1. Click "📊 Data Explorer" tab
2. View all products in table
3. See sync status
4. Export as JSON/CSV

---

## 📝 Expected Output

### Data Loading
```
[Step 1] Loading products.json...
✓ Loaded 100 products

[Step 2] Validating products...
✓ Validated 100/100 products

[Step 3] Initializing database...
✓ Database initialized

[Step 5] Ingesting products and generating embeddings...
[1/100] Processing: Sony WH-1000XM5...
[2/100] Processing: Bose QuietComfort...
...
✓ Products in database: 100
✓ Embeddings in vector store: 100
```

### Health Check
```bash
curl http://localhost:8000/health
```

Response:
```json
{
  "status": "operational",
  "database": "connected",
  "vector_store": "connected (100 embeddings)"
}
```

---

## 🆘 Troubleshooting

### Issue: "ModuleNotFoundError"
```bash
# Make sure virtual environment is activated
Windows:  .\venv\Scripts\activate
Mac/Linux: source venv/bin/activate
```

### Issue: "GEMINI_API_KEY not found"
```bash
# Set it in terminal first
Windows:  set GEMINI_API_KEY=your_key_here
Mac/Linux: export GEMINI_API_KEY=your_key_here

# Then run the app
python main.py
```

### Issue: "Port 8000 already in use"
```bash
# Windows - find and kill the process
netstat -ano | findstr :8000
taskkill /PID <PID> /F

# Or use different port
python main.py --port 8001
```

### Issue: "No module named 'chromadb'"
```bash
# Upgrade pip first
python -m pip install --upgrade pip

# Then reinstall
pip install --upgrade -r requirements.txt
```

---

## 📚 Next Steps

### Explore Features
- [Product Management](http://localhost:8501): Add/edit/delete products
- [RAG Search](http://localhost:8501): Natural language search
- [Data Explorer](http://localhost:8501): Monitor database and vectors
- [API Docs](http://localhost:8000/docs): Interactive API documentation

### Read Documentation
- `README.md` - Complete feature overview
- `SETUP_INSTRUCTIONS.md` - Detailed setup guide
- `DEPLOYMENT.md` - Production deployment guide
- `PROJECT_SUMMARY.md` - Project architecture

### Run Evaluations
```bash
cd backend
python evals.py
```

This generates:
- `eval_report.md` - Evaluation metrics
- `eval_results.json` - Detailed results

---

## 🔗 API Examples

### Search for Products
```bash
curl -X POST http://localhost:8000/api/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "best yoga mat eco-friendly",
    "category": "Yoga Mats",
    "price_max": 100,
    "top_k": 5
  }'
```

### Add Product
```bash
curl -X POST http://localhost:8000/api/products \
  -H "Content-Type: application/json" \
  -d '{
    "title": "New Headphones",
    "category": "Wireless Headphones",
    "brand": "Sony",
    "price": 299.99,
    "rating": 4.5,
    "review_count": 100,
    "description": "Great sound. Comfortable fit. Long battery. Perfect for daily use.",
    "features": ["Noise cancellation", "30 hour battery", "Bluetooth 5.0"],
    "image_url": "https://example.com/image.jpg"
  }'
```

### Get All Products
```bash
curl http://localhost:8000/api/products?limit=10
```

### System Health
```bash
curl http://localhost:8000/health
```

---

## 💡 Tips

1. **First Load** takes 2-5 minutes (embedding generation)
2. **Subsequent searches** are instant
3. **Edit products** - Changes auto-embed with DB sync
4. **Add images** - Upload local files or paste URLs
5. **Export data** - JSON/CSV export from Data Explorer

---

## 📊 System Features

✅ Multimodal search (text + images)  
✅ Full CRUD operations  
✅ Real-time data monitoring  
✅ AI-powered answers  
✅ Automatic synchronization  
✅ Production ready  

---

## 🚀 Production Deployment

When ready for production:
1. Follow `DEPLOYMENT.md` for detailed instructions
2. Use PostgreSQL instead of SQLite
3. Configure environment variables securely
4. Set up monitoring and backups
5. Use Docker or Kubernetes for orchestration

---

## ❓ Questions?

- Check `README.md` for features overview
- Check `SETUP_INSTRUCTIONS.md` for detailed setup
- Check source code comments for implementation details
- Visit `/docs` endpoint for API documentation

---

**Time to First Search:** ⏱️ ~5 minutes  
**Status:** ✅ Production Ready  
**Version:** 1.0.0

**Enjoy your RAG system!** 🎉
