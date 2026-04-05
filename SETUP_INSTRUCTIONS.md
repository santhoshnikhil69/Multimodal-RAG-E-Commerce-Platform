# Setup Instructions

Complete guide to set up and run the Multimodal RAG E-Commerce Platform.

## Prerequisites

### Required
- Python 3.10 or higher
- pip (Python package manager)
- Google Gemini API Key (free tier available)
- 2GB RAM minimum
- Internet connection

### Recommended
- Conda (for easier environment management)
- Docker & Docker Compose (for containerized deployment)
- PostgreSQL (for production database)
- Git (for version control)

### Getting Gemini API Key (Free)

1. Visit: https://makersuite.google.com/app/apikey
2. Click "Create API Key"
3. Copy the key to a safe location
4. We'll use this in setup step 2

---

## Option 1: Local Setup (Recommended for Development)

### Step 1: Project Structure

```
RAG/
├── backend/
│   ├── main.py
│   ├── database.py
│   ├── vector_store.py
│   ├── ingest.py
│   ├── load_data.py
│   ├── retriever.py
│   ├── generator.py
│   ├── evals.py
│   ├── products.json
│   └── requirements.txt
├── frontend/
│   ├── app.py
│   └── requirements.txt
└── README.md
```

### Step 2: Backend Setup

```bash
# Navigate to backend directory
cd RAG/backend

# Create Python virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
.\venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Create .env file with your API key
# Windows:
type NUL > .env
# Linux/Mac:
touch .env

# Edit .env and add:
# GEMINI_API_KEY=your_api_key_here
```

### Step 3: Load Data

```bash
# From backend directory (with venv activated)

# Run data loading script
python load_data.py --json products.json

# Expected output:
# [✓] Loaded 100 products
# [✓] Validated 100/100 products
# [✓] Products in database: 100
# [✓] Embeddings in vector store: 100
```

### Step 4: Start Backend Server

```bash
# From backend directory (with venv activated)
python main.py

# Output should show:
# INFO: Uvicorn running on http://0.0.0.0:8000
# INFO: Application startup complete

# Test health endpoint in new terminal:
curl http://localhost:8000/health
# Should return: {"status": "operational", "database": "connected", ...}
```

### Step 5: Frontend Setup

```bash
# In NEW terminal, navigate to frontend directory
cd RAG/frontend

# Create Python virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
.\venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run Streamlit application
streamlit run app.py

# Browser automatically opens at http://localhost:8501
# Otherwise manually visit: http://localhost:8501
```

### Step 6: Verify Installation

Open browser and check:

1. **Backend Health**: http://localhost:8000/health
   - Should show: `{"status": "operational", ...}`

2. **API Docs**: http://localhost:8000/docs
   - Interactive Swagger UI with all endpoints

3. **Frontend**: http://localhost:8501
   - Streamlit application loaded with navigation

---

## Option 2: Docker Setup (Recommended for Production)

### Prerequisites
- Docker installed (https://docs.docker.com/get-docker/)
- Docker Compose installed (usually included with Docker)

### Setup

```bash
# From RAG root directory

# 1. Create .env file
echo GEMINI_API_KEY=your_api_key_here > .env

# 2. Build and start containers
docker-compose up --build

# First run takes 5-10 minutes for image building
# Subsequent runs are much faster
```

### Access Services

- **Backend API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Frontend UI**: http://localhost:8501

### useful Docker Commands

```bash
# View container logs
docker-compose logs backend
docker-compose logs frontend

# Stop containers
docker-compose down

# Rebuild images
docker-compose build --no-cache

# Run specific service
docker-compose up backend
```

---

## Testing the Installation

### 1. Test Backend API

```bash
# Using curl
curl -X GET http://localhost:8000/health

# Using Python requests
python -c "import requests; print(requests.get('http://localhost:8000/health').json())"
```

### 2. Test RAG Search

```bash
# Using curl with JSON
curl -X POST http://localhost:8000/api/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "noise-cancelling headphones under 100 dollars",
    "image_url": null,
    "category": null,
    "price_min": 0,
    "price_max": 100,
    "top_k": 5
  }'
```

### 3. Test Frontend

1. Open http://localhost:8501
2. Click "🔍 RAG Search" tab
3. Enter search query: "noise-cancelling headphones"
4. Click "Search" button
5. Should see generated answer and product results

---

## Troubleshooting

### Issue: "ModuleNotFoundError: No module named 'fastapi'"

**Solution:**
```bash
# Make sure virtual environment is activated
.\venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/Mac

# Install requirements again
pip install -r requirements.txt
```

### Issue: "GEMINI_API_KEY not found"

**Windows:**
```bash
# Set environment variable
set GEMINI_API_KEY=your_key_here

# Verify it's set
echo %GEMINI_API_KEY%

# For permanent setup, edit .env file in backend/
# Add: GEMINI_API_KEY=your_key_here
```

**Linux/Mac:**
```bash
# Set environment variable
export GEMINI_API_KEY=your_key_here

# Verify it's set
echo $GEMINI_API_KEY
```

### Issue: "Address already in use :8000"

**Solution:**
```bash
# Windows - find and kill process on port 8000
netstat -ano | findstr :8000
taskkill /PID <PID> /F

# Linux/Mac - find and kill process on port 8000
lsof -i :8000
kill -9 <PID>

# Or use different port
python main.py --port 8001
```

### Issue: "No module named 'chromadb'"

**Solution:**
```bash
# Upgrade pip
python -m pip install --upgrade pip

# Reinstall requirements
pip install --upgrade -r requirements.txt
```

### Issue: "Database locked" error

**Solution:**
```bash
# Delete database and reload
# Backup your data first if needed
rm products.db
python load_data.py --json products.json
```

---

## Data Loading Troubleshooting

### Issue: "JSON parsing error"

**Solution:**
1. Verify `products.json` is valid JSON:
   ```bash
   python -m json.tool products.json > /dev/null && echo "Valid JSON"
   ```

2. Products must have all required fields:
   ```
   - product_id
   - title
   - category
   - brand
   - price
   - rating
   - review_count
   - description (min 3 sentences)
   - features (min 3 items)
   - image_url
   ```

### Issue: "Embedding generation failed"

**Solution:**
1. Verify API key is correct
2. Check internet connection
3. Verify Gemini API is accessible
4. Try with fewer products first

---

## Environment Variables

Create a `.env` file in backend directory:

```bash
# Required
GEMINI_API_KEY=your_api_key_here

# Optional (defaults shown)
DATABASE_URL=sqlite:///./products.db
CHROMA_PERSIST_DIR=./chroma_data
API_HOST=0.0.0.0
API_PORT=8000
```

---

## Next Steps

### 1. Explore the Application
- Try RAG Search with different queries
- Add new products in Product Management
- View data in Data Explorer

### 2. Run Evaluations
```bash
cd backend
python evals.py
```

### 3. Review Documentation
- Read [README.md](README.md) for features overview
- Check [API Docs](http://localhost:8000/docs) for endpoints
- Review source code for implementation details

### 4. Production Deployment
- Set up PostgreSQL database
- Configure environment variables for production
- Use Gunicorn or similar for FastAPI
- Deploy frontend to Streamlit Cloud or custom server
- Set up monitoring and logging

---

## Quick Checklists

### Before First Use
- [ ] Python 3.10+ installed
- [ ] Gemini API key obtained
- [ ] Virtual environments created
- [ ] Dependencies installed
- [ ] products.json in backend directory
- [ ] Data loaded successfully

### After Installation
- [ ] Backend server running on :8000
- [ ] Frontend running on :8501
- [ ] Health check passing
- [ ] Can perform RAG search
- [ ] Can add/edit/delete products
- [ ] Data Explorer showing products

### Before Production
- [ ] All tests passing
- [ ] Evaluation metrics acceptable
- [ ] Database backed up
- [ ] API rate limiting configured
- [ ] CORS properly configured
- [ ] Environment variables secured
- [ ] SSL/TLS certificates in place
- [ ] Monitoring set up

---

## Support

### Documentation
- Main README: [README.md](README.md)
- API Documentation: http://localhost:8000/docs
- Google Gemini API: https://ai.google.dev/
- Streamlit Docs: https://docs.streamlit.io/

### Common Issues
1. Check section "Troubleshooting" above
2. Verify all prerequisites are installed
3. Check terminal output for error messages
4. Review application logs

---

## System Requirements

### Minimum
- CPU: 2 cores
- RAM: 2GB
- Storage: 1GB (plus 1GB for data)
- Network: Broadband

### Recommended
- CPU: 4+ cores
- RAM: 8GB+
- Storage: 10GB SSD
- Network: High-speed broadband

### Tested Environments
- Windows 10/11
- macOS 11+
- Ubuntu 20.04+
- Docker (all platforms)

---

## Performance Tips

### Database
- SQLite is fine for development (<10K products)
- Use PostgreSQL for production (>10K products)
- Add indexes for common queries

### Vector Store
- Chroma is fast for <100K embeddings
- Consider Pinecone/Weaviate for larger scale
- Regular re-indexing improves performance

### API
- Use caching for frequently accessed products
- Implement pagination for large result sets
- Monitor slow queries

### Frontend
- Enable Streamlit caching where possible
- Limit concurrent users for local setup
- Deploy to Streamlit Cloud for production

---

**Last Updated:** 2026-04-05  
**Version:** 1.0.0
