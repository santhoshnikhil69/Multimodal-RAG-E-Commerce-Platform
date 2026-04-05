# Production Deployment Guide

Complete guide for deploying the Multimodal RAG E-Commerce Platform to production.

## Pre-Deployment Checklist

- [ ] All tests passing locally
- [ ] Evaluation metrics acceptable (>70% on all metrics)
- [ ] Database backup strategy in place
- [ ] API keys stored securely (not in code)
- [ ] CORS properly configured
- [ ] Rate limiting configured
- [ ] Logging and monitoring set up
- [ ] SSL/TLS certificates ready
- [ ] Database migrations automated
- [ ] Backup and recovery procedures documented

---

## Option 1: Cloud Deployment (Recommended)

### Backend Deployment on Google Cloud Run

```bash
# 1. Build and push Docker image
gcloud builds submit --tag gcr.io/PROJECT_ID/rag-backend

# 2. Deploy to Cloud Run
gcloud run deploy rag-backend \
  --image gcr.io/PROJECT_ID/rag-backend \
  --platform managed \
  --region us-central1 \
  --memory 2Gi \
  --cpu 1 \
  --set-env-vars GEMINI_API_KEY=your_key \
  --allow-unauthenticated
```

### Frontend Deployment on Streamlit Cloud

1. Push code to GitHub repository
2. Visit https://streamlit.io/cloud
3. Click "New app"
4. Connect GitHub repository
5. Select `frontend/app.py` as main file
6. Configure environment variables in Secrets

### Database Deployment

**PostgreSQL on Cloud SQL:**
```bash
gcloud sql instances create rag-db \
  --database-version POSTGRES_14 \
  --tier db-f1-micro \
  --region us-central1
```

**Update connection string:**
```
DATABASE_URL=postgresql://user:password@cloud-sql-proxy:5432/rag_db
```

---

## Option 2: Self-Hosted Deployment (VPS)

### Prerequisites
- Ubuntu 20.04+ VPS (2GB+ RAM)
- Domain name and DNS configured
- SSH access to server

### Step 1: Server Setup

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install dependencies
sudo apt install -y docker.io docker-compose nginx postgresql postgresql-contrib

# Start services
sudo systemctl enable docker
sudo systemctl start docker
sudo usermod -aG docker $USER
```

### Step 2: Database Setup

```bash
# Create PostgreSQL database
sudo -u postgres createdb rag_db
sudo -u postgres createuser rag_user
sudo -u postgres psql -c "ALTER USER rag_user WITH PASSWORD 'strong_password';"
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE rag_db TO rag_user;"
```

### Step 3: Application Deployment

```bash
# Clone repository
git clone https://github.com/yourusername/rag.git
cd rag

# Create .env with production values
cat > .env << EOF
GEMINI_API_KEY=your_key_here
DATABASE_URL=postgresql://rag_user:strong_password@localhost/rag_db
EOF

# Deploy with Docker Compose
docker-compose up -d
```

### Step 4: Nginx Reverse Proxy

```bash
# Create Nginx config
sudo tee /etc/nginx/sites-available/rag << EOF
upstream backend {
    server localhost:8000;
}

upstream frontend {
    server localhost:8501;
}

server {
    listen 80;
    server_name yourdomain.com;
    client_max_body_size 100M;

    # Redirect HTTP to HTTPS
    return 301 https://\$server_name\$request_uri;
}

server {
    listen 443 ssl http2;
    server_name yourdomain.com;
    client_max_body_size 100M;

    ssl_certificate /path/to/cert.crt;
    ssl_certificate_key /path/to/key.key;

    # Backend API
    location /api {
        proxy_pass http://backend;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    # Frontend UI
    location / {
        proxy_pass http://frontend;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
    }
}
EOF

# Enable site
sudo ln -s /etc/nginx/sites-available/rag /etc/nginx/sites-enabled/
sudo systemctl restart nginx
```

### Step 5: SSL/TLS with Let's Encrypt

```bash
# Install Certbot
sudo apt install -y certbot python3-certbot-nginx

# Get certificate
sudo certbot certonly --standalone -d yourdomain.com

# Update Nginx config with certificate paths
# Then restart: sudo systemctl restart nginx
```

---

## Docker Compose Production Deployment

### Production docker-compose.yml

```yaml
version: '3.8'

services:
  db:
    image: postgres:14
    environment:
      POSTGRES_DB: rag_db
      POSTGRES_USER: rag_user
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - db_data:/var/lib/postgresql/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U rag_user"]
      interval: 10s
      timeout: 5s
      retries: 5

  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    environment:
      GEMINI_API_KEY: ${GEMINI_API_KEY}
      DATABASE_URL: postgresql://rag_user:${DB_PASSWORD}@db:5432/rag_db
      CHROMA_PERSIST_DIR: /data/chroma
    volumes:
      - backend_data:/data
    depends_on:
      db:
        condition: service_healthy
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
      interval: 30s
      timeout: 10s
      retries: 3

  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
    ports:
      - "8501:8501"
    environment:
      STREAMLIT_API_URL: http://backend:8000/api
    depends_on:
      - backend
    restart: unless-stopped

volumes:
  db_data:
  backend_data:
```

---

## Monitoring and Maintenance

### Application Monitoring

```bash
# Check container status
docker-compose ps

# View logs
docker-compose logs -f backend
docker-compose logs -f frontend

# Monitor resource usage
docker stats
```

### Database Backups

```bash
# Automated daily backup script
cat > /home/ubuntu/backup.sh << 'EOF'
#!/bin/bash
BACKUP_DIR="/backups/rag"
DATE=$(date +%Y%m%d_%H%M%S)

mkdir -p $BACKUP_DIR

# Backup PostgreSQL
pg_dump -h localhost -U rag_user -d rag_db | \
  gzip > $BACKUP_DIR/rag_db_$DATE.sql.gz

# Keep only last 30 days
find $BACKUP_DIR -mtime +30 -delete

echo "Backup completed: $BACKUP_DIR/rag_db_$DATE.sql.gz"
EOF

chmod +x /home/ubuntu/backup.sh

# Add to crontab for daily backups at 2 AM
crontab -l | { cat; echo "0 2 * * * /home/ubuntu/backup.sh"; } | crontab -
```

### Health Monitoring

```bash
# Health check endpoint
curl https://yourdomain.com/api/health

# Response should include status and metrics
{
  "status": "operational",
  "database": "connected",
  "vector_store": "connected (100 embeddings)"
}
```

---

## Performance Optimization

### Backend Optimization

```bash
# Use Gunicorn with multiple workers
gunicorn -w 4 -b 0.0.0.0:8000 main:app

# Or with uvicorn workers
gunicorn -w 4 -k uvicorn.workers.UvicornWorker main:app
```

### Database Optimization

```sql
-- Create indexes for common queries
CREATE INDEX idx_product_category ON products(category);
CREATE INDEX idx_product_price ON products(price);
CREATE INDEX idx_product_rating ON products(rating);
CREATE INDEX idx_product_updated ON products(updated_at DESC);

-- Analyze query performance
EXPLAIN ANALYZE SELECT * FROM products WHERE category = 'Running Shoes';
```

### Caching Layer

```bash
# Add Redis for caching
docker run -d -p 6379:6379 redis:latest

# Update backend to use Redis
# Install: pip install redis
```

---

## Scaling Considerations

### Horizontal Scaling

- **Load Balancer**: Use AWS ALB or Nginx as reverse proxy
- **Multiple Backend Instances**: Deploy multiple backend containers
- **Vector Store**: Consider Pinecone/Weaviate for >100K vectors
- **Database**: Use read replicas for scaling reads

### Vertical Scaling

- Increase server CPU/RAM
- Optimize database queries
- Implement caching layers
- Use CDN for static assets

---

## Security Hardening

### Environment Variables

```bash
# Use .env file with restricted permissions
chmod 600 .env

# Or use Docker secrets (swarm mode)
docker secret create gemini_key -
docker service create --secret gemini_key myapp
```

### API Security

```python
# Add rate limiting
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

@app.post("/api/search")
@limiter.limit("10/minute")
async def rag_search(request, query):
    # Implementation
    pass
```

### CORS Configuration

```python
# Restrict CORS to specific domains
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://yourdomain.com"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)
```

---

## Disaster Recovery

### Backup Strategy

1. **Daily Database Backups** - Automated via cron
2. **Weekly Full System Backups** - All code and data
3. **Off-Site Storage** - Store on S3 or cloud storage
4. **Version Control** - All code in Git repository

### Recovery Procedures

```bash
# Restore from backup
gunzip < /backups/rag/rag_db_backup.sql.gz | \
  psql -h localhost -U rag_user -d rag_db

# Verify restoration
psql -h localhost -U rag_user -d rag_db \
  -c "SELECT COUNT(*) FROM products;"
```

---

## Logging and Monitoring

### Application Logging

```python
import logging
import json_logging

# Configure structured logging
json_logging.init_flask(app)
json_logging.init_non_flask()

logger = logging.getLogger(__name__)
logger.info("Event occurred", extra={"event": "search", "query": "headphones"})
```

### Monitoring Services

- **Prometheus** - Metrics collection
- **Grafana** - Metrics visualization
- **ELK Stack** - Log aggregation
- **UptimeRobot** - Uptime monitoring

---

## Troubleshooting Production Issues

### High Memory Usage

```bash
# Check memory consumption
docker stats

# Restart services if needed
docker-compose restart backend
```

### Database Connection Issues

```bash
# Test connection
psql -h db -U rag_user -d rag_db -c "SELECT 1;"

# Check PostgreSQL logs
docker-compose logs db | tail -100
```

### Vector Store Degradation

```bash
# Re-index vector store
python evals.py  # Validate performance

# If necessary, rebuild:
# 1. Export current vectors
# 2. Delete vector store
# 3. Re-embed products
```

---

## Cost Estimation

### Cloud Run Deployment
- Compute: $0.00002400 per vCPU-second
- Memory: $0.00000250 per GB-second
- Estimated: $10-50/month for low-medium traffic

### Self-Hosted VPS
- Base Server: $5-20/month
- Database: Included
- Storage: $10/month
- Estimated: $15-30/month

### Professional Hosting
- Dedicated Backend: $50-200/month
- Database: $20-100/month
- CDN/Load Balancer: $30-100/month
- Monitoring: $10-50/month

---

## Maintenance Schedule

### Daily
- Monitor application health
- Check error logs
- Review performance metrics

### Weekly
- Database optimization
- Security updates review
- Performance analysis

### Monthly
- Backups verification
- Disaster recovery drill
- Capacity planning review

### Quarterly
- Security audit
- Performance benchmarking
- Infrastructure review

---

## Support and Documentation

- GitHub Issues: Track bugs and features
- API Documentation: `/docs` endpoint
- Monitoring Dashboard: Grafana/Datadog
- Runbooks: Documented procedures for common tasks

---

**Last Updated:** 2026-04-05  
**Version:** 1.0.0
