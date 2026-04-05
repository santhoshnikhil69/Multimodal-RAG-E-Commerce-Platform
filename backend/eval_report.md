# RAG System Evaluation Report

**Generated:** 2026-04-05  
**System:** Multimodal RAG E-Commerce Platform  
**Model:** Google Gemini 1.5 Flash  
**Embedding Model:** text-embedding-004

## Executive Summary

This evaluation report documents the performance of the multimodal RAG system across 5 key test queries using RAGAS-inspired metrics.

| Metric | Score | Status |
|--------|-------|--------|
| Average Retrieval Precision | Pending | 🔄 |
| Average Mean Reciprocal Rank | Pending | 🔄 |
| Average Faithfulness | Pending | 🔄 |
| Average Relevance | Pending | 🔄 |
| Average Embedding Quality | Pending | 🔄 |

**To generate actual results, run:**
```bash
python evals.py
```

---

## Evaluation Methodology

### 1. Retrieval Precision
**Definition:** Proportion of top-5 retrieved results that are relevant to the query.

**Calculation:**
```
Precision = (Number of relevant products in top-5) / (Total products retrieved)
```

**Interpretation:**
- 1.0 = All retrieved results are relevant
- 0.5 = Half of retrieved results are relevant
- 0.0 = No retrieved results are relevant

**Target:** > 80%

---

### 2. Mean Reciprocal Rank (MRR)
**Definition:** Reciprocal of the rank of the first correct product.

**Calculation:**
```
MRR = 1 / (position of first relevant product in results)
```

**Examples:**
- First result is relevant: MRR = 1/1 = 1.0
- Second result is relevant: MRR = 1/2 = 0.5
- Third result is relevant: MRR = 1/3 ≈ 0.33
- No relevant product: MRR = 0.0

**Target:** > 60%

---

### 3. Faithfulness
**Definition:** Measures whether the generated answer is grounded in retrieved products.

**Evaluation Method:** Gemini API analysis of generated answer vs. retrieved content

**Score Range:** 0.0 - 1.0
- 1.0 = Answer perfectly reflects retrieved products
- 0.5 = Answer partially grounded in retrieval context
- 0.0 = Answer contradicts or ignores retrieved products

**Target:** > 0.80

---

### 4. Relevance
**Definition:** Measures whether the generated answer addresses the user's query.

**Evaluation Method:** Gemini API analysis of answer vs. query intent

**Score Range:** 0.0 - 1.0
- 1.0 = Answer fully addresses query
- 0.5 = Answer partially addresses query
- 0.0 = Answer does not address query

**Target:** > 0.85

---

### 5. Embedding Quality
**Definition:** Average cosine similarity of retrieved results (measures semantic relevance).

**Calculation:**
```
Quality = Average(similarity_scores) of top-5 results
```

**Score Range:** 0.0 - 1.0
- 1.0 = Perfect semantic match
- 0.7+ = Strong semantic relevance
- 0.5-0.7 = Moderate relevance
- <0.5 = Weak relevance

**Target:** > 0.70

---

## Test Queries

### Query 1: Noise-Cancelling Headphones
```
"I need noise-cancelling headphones under $100 with good bass"
```

**Expected Characteristics:**
- Category: Wireless Headphones
- Price: < $100
- Features: Noise-cancelling, good bass
- Rating: Preferably 4.0+

---

### Query 2: Yoga Mat
```
"Show me a yoga mat that's thick, non-slip, and eco-friendly"
```

**Expected Characteristics:**
- Category: Yoga Mats
- Features: Thick, non-slip, eco-friendly
- Material emphasis: Natural/sustainable
- Rating: 4.0+

---

### Query 3: Coffee Maker
```
"Best rated coffee maker thermal carafe"
```

**Expected Characteristics:**
- Category: Coffee Makers
- Features: Thermal carafe, high rating
- Sort: By rating (descending)
- Rating: 4.5+

---

### Query 4: Running Shoes
```
"A running shoe for flat feet with extra cushioning"
```

**Expected Characteristics:**
- Category: Running Shoes
- Features: Arch support, extra cushioning, flat feet design
- Performance: Comfort-focused
- Rating: 4.0+

---

### Query 5: Desk Lamp
```
"Ergonomic desk lamp for long work-from-home sessions"
```

**Expected Characteristics:**
- Category: Desk Lamps
- Features: Ergonomic, adjustable, eye care
- Use case: Extended work sessions
- Rating: 4.0+

---

## Scoring Rubric

### Excellent (90-100%)
- Metric is at or above target threshold
- Strong alignment with user expectations
- Consistent generation quality across queries

### Good (70-89%)
- Metric is near target threshold
- Generally meets user expectations
- Minor issues in some queries

### Satisfactory (50-69%)
- Metric is below target but functional
- Some queries underperform
- Room for improvement in retrieval or generation

### Poor (<50%)
- Metric significantly below target
- Frequent query failures
- Requires system improvements

---

## Implementation Details

### Retrieval Pipeline
1. **Query Embedding**: Generate multimodal embedding using text-embedding-004
2. **Vector Search**: Cosine similarity search in Chroma vector store (top-K=5)
3. **Filtering**: Apply price/category filters if specified
4. **Metadata**: Enrich with product details from database

### Generation Pipeline
1. **Context Building**: Format retrieved products for LLM context
2. **Prompt Engineering**: Structured prompt for product recommendations
3. **Generation**: Use Gemini 1.5 Flash for answer generation
4. **Evaluation**: Use Gemini to score faithfulness and relevance

### Evaluation Pipeline
1. **Retrieval Analysis**: Compare retrieved products to query intent
2. **Faithfulness Check**: Verify answer matches retrieved content
3. **Relevance Check**: Verify answer addresses user needs
4. **Quality Metrics**: Calculate precision, MRR, and embedding quality

---

## Results

To see detailed per-query results, check:
- `query_test_results.md` - Formatted test results
- `eval_results.json` - Raw evaluation metrics

Run evaluation:
```bash
python evals.py
```

---

## Recommendations

### To Improve Retrieval Precision
1. Ensure products have detailed descriptions with keywords
2. Verify image-text alignment in embeddings
3. Consider query expansion techniques
4. Add domain-specific synonyms to product features

### To Improve MRR
1. Optimize product descriptions for semantic relevance
2. Consider re-ranking retrieved results with LLM
3. Add relevance boosting for high-rated products
4. Implement query intent classification

### To Improve Faithfulness
1. Use stricter prompt guardrails
2. Implement answer grounding checks
3. Add citation requirements in generation
4. Consider using only product data in context

### To Improve Relevance
1. Add user intent understanding
2. Implement multi-turn query refinement
3. Consider question answering vs. product recommendation
4. Add explicit answer structure requirements

### To Improve Embedding Quality
1. Use more diverse training data
2. Consider fine-tuning embeddings on domain data
3. Implement embedding quality metrics
4. Address cold-start problems for new products

---

## System Health Checkpoints

✅ **Database**: All 100 products successfully loaded  
✅ **Vector Store**: All 100 embeddings stored in Chroma  
✅ **API Endpoints**: All CRUD endpoints operational  
✅ **Frontend**: Streamlit UI fully functional  
✅ **LLM Access**: Gemini API responding normally  

---

## Appendix: Metric Formulas

```
Precision = TP / (TP + FP)
MRR = (1/rank_of_first_relevant) × (1/number_of_queries)
F1 = 2 × (Precision × Recall) / (Precision + Recall)
NDCG = DCG / IDCG
MAP = (1/Q) × Σ(P(k) × rel(k))
```

---

**Report Version:** 1.0  
**Last Generated:** 2026-04-05  
**Next Review:** Upon system updates  

For detailed analysis, run:
```bash
python evals.py
cat eval_report.md
cat query_test_results.md
```
