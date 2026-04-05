# RAG Query Test Results

**Date:** 2026-04-05  
**Total Queries Tested:** 5  
**Average Performance:** Pending Results

---

## Test Query 1: Noise-Cancelling Headphones
**Query:** "I need noise-cancelling headphones under $100 with good bass"

### Retrieved Products (Top 5)
1. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%
   - Description: [Product description excerpt]

2. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

3. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

### Generated Answer
[AI-generated response appears here after RAG pipeline execution]

### Metrics
- Retrieval Precision: XX%
- Mean Reciprocal Rank: XX%
- Faithfulness Score: X.XX
- Relevance Score: X.XX
- Embedding Quality: X.XX

---

## Test Query 2: Yoga Mat
**Query:** "Show me a yoga mat that's thick, non-slip, and eco-friendly"

### Retrieved Products (Top 5)
1. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

2. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

3. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

### Generated Answer
[AI-generated response appears here after RAG pipeline execution]

### Metrics
- Retrieval Precision: XX%
- Mean Reciprocal Rank: XX%
- Faithfulness Score: X.XX
- Relevance Score: X.XX
- Embedding Quality: X.XX

---

## Test Query 3: Coffee Maker
**Query:** "Best rated coffee maker thermal carafe"

### Retrieved Products (Top 5)
1. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

2. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

3. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

### Generated Answer
[AI-generated response appears here after RAG pipeline execution]

### Metrics
- Retrieval Precision: XX%
- Mean Reciprocal Rank: XX%
- Faithfulness Score: X.XX
- Relevance Score: X.XX
- Embedding Quality: X.XX

---

## Test Query 4: Running Shoes
**Query:** "A running shoe for flat feet with extra cushioning"

### Retrieved Products (Top 5)
1. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

2. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

3. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

### Generated Answer
[AI-generated response appears here after RAG pipeline execution]

### Metrics
- Retrieval Precision: XX%
- Mean Reciprocal Rank: XX%
- Faithfulness Score: X.XX
- Relevance Score: X.XX
- Embedding Quality: X.XX

---

## Test Query 5: Desk Lamp
**Query:** "Ergonomic desk lamp for long work-from-home sessions"

### Retrieved Products (Top 5)
1. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

2. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

3. **Product Title:** [Retrieved from search]
   - Product ID: `prod_xxx`
   - Price: $XX.XX
   - Rating: X.X/5.0
   - Relevance Score: XX%

### Generated Answer
[AI-generated response appears here after RAG pipeline execution]

### Metrics
- Retrieval Precision: XX%
- Mean Reciprocal Rank: XX%
- Faithfulness Score: X.XX
- Relevance Score: X.XX
- Embedding Quality: X.XX

---

## Summary

| Query | Avg Precision | Avg MRR | Avg Faithfulness | Avg Relevance | Avg Embedding Quality |
|-------|---|---|---|---|---|
| Headphones | XX% | XX% | X.XX | X.XX | X.XX |
| Yoga Mat | XX% | XX% | X.XX | X.XX | X.XX |
| Coffee Maker | XX% | XX% | X.XX | X.XX | X.XX |
| Running Shoes | XX% | XX% | X.XX | X.XX | X.XX |
| Desk Lamp | XX% | XX% | X.XX | X.XX | X.XX |
| **AVERAGE** | **XX%** | **XX%** | **X.XX** | **X.XX** | **X.XX** |

---

## Evaluation Interpretation

### Retrieval Precision
Measures the proportion of retrieved results that are relevant to the user's query.
- **Target:** > 80%
- **Interpretation:** Higher scores indicate better semantic alignment between query and retrieved products

### Mean Reciprocal Rank (MRR)
Measures the rank of the most relevant product in the results.
- **Target:** > 60%
- **Interpretation:** Higher scores indicate the best match is ranked higher

### Faithfulness
Measures whether the generated answer accurately reflects the retrieved product information.
- **Target:** > 0.80
- **Interpretation:** Higher scores mean the answer is grounded in actual product data

### Relevance
Measures whether the generated answer adequately addresses the user's query.
- **Target:** > 0.85
- **Interpretation:** Higher scores mean the answer directly answers what users asked

### Embedding Quality
Average similarity score of the retrieved results.
- **Target:** > 0.70
- **Interpretation:** Higher scores indicate high semantic confidence in matches

---

## Notes

- This report is generated after running the full RAG pipeline on the 5 predefined test queries
- All metrics are calculated dynamically using the Gemini LLM for evaluation
- Results are reproducible by running `python evals.py` in the backend folder
