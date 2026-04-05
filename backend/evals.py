"""Evaluation suite for RAG system using custom metrics."""

from typing import List, Dict
from retriever import RAGRetriever
from generator import RAGGenerator
import json
from datetime import datetime


class RAGEvaluator:
    """Evaluate RAG system performance on test queries."""

    def __init__(self):
        """Initialize evaluator with retriever and generator."""
        self.retriever = RAGRetriever()
        self.generator = RAGGenerator()

    def evaluate_retrieval_precision(
        self,
        query: str,
        retrieved_products: List[Dict],
        ground_truth_products: List[str],
    ) -> float:
        """
        Evaluate retrieval precision: are the top-5 retrieved items relevant?
        
        Args:
            query: User query
            retrieved_products: List of retrieved product dicts
            ground_truth_products: List of product IDs that are relevant to the query
            
        Returns:
            Precision score (0-1)
        """
        if not ground_truth_products:
            return 1.0
        
        retrieved_ids = [p["product_id"] for p in retrieved_products[:5]]
        relevant_count = len(set(retrieved_ids) & set(ground_truth_products))
        
        return relevant_count / len(retrieved_ids) if retrieved_ids else 0.0

    def evaluate_mean_reciprocal_rank(
        self,
        retrieved_products: List[Dict],
        ground_truth_products: List[str],
    ) -> float:
        """
        Calculate Mean Reciprocal Rank (MRR) of the correct product.
        
        Args:
            retrieved_products: List of retrieved products
            ground_truth_products: List of relevant product IDs
            
        Returns:
            MRR score
        """
        for i, product in enumerate(retrieved_products, 1):
            if product["product_id"] in ground_truth_products:
                return 1.0 / i
        
        return 0.0

    def evaluate_faithfulness(
        self,
        query: str,
        generated_answer: str,
        retrieved_products: List[Dict],
    ) -> float:
        """
        Evaluate if the generated answer is grounded in retrieved context.
        
        Args:
            query: User query
            generated_answer: Generated answer text
            retrieved_products: Retrieved products used for generation
            
        Returns:
            Faithfulness score (0-1)
        """
        return self.generator.evaluate_answer_faithfulness(
            query, generated_answer, retrieved_products
        )

    def evaluate_relevance(
        self,
        query: str,
        generated_answer: str,
    ) -> float:
        """
        Evaluate if the generated answer addresses the user's query.
        
        Args:
            query: User query
            generated_answer: Generated answer text
            
        Returns:
            Relevance score (0-1)
        """
        return self.generator.evaluate_answer_relevance(query, generated_answer)

    def evaluate_embedding_quality(
        self,
        retrieved_products: List[Dict],
    ) -> float:
        """
        Evaluate embedding quality by checking similarity scores.
        
        Args:
            retrieved_products: List of retrieved products with similarity scores
            
        Returns:
            Average similarity score (0-1)
        """
        if not retrieved_products:
            return 0.0
        
        similarity_scores = [
            p.get("similarity_score", 0) for p in retrieved_products
        ]
        
        return sum(similarity_scores) / len(similarity_scores)

    def run_evaluation(self, test_queries: List[Dict]) -> Dict:
        """
        Run comprehensive evaluation on test queries.
        
        Args:
            test_queries: List of test query dicts with:
                - query: Query text
                - ground_truth_products: List of relevant product IDs
                
        Returns:
            Evaluation results dictionary
        """
        results = {
            "timestamp": datetime.utcnow().isoformat(),
            "test_queries": test_queries,
            "evaluations": [],
            "summary": {}
        }
        
        retrieval_precisions = []
        mrr_scores = []
        faithfulness_scores = []
        relevance_scores = []
        embedding_quality_scores = []
        
        for test_query in test_queries:
            query = test_query["query"]
            ground_truth = test_query.get("ground_truth_products", [])
            
            # Retrieve products
            retrieved = self.retriever.search(
                query_text=query,
                top_k=5,
            )
            
            if not retrieved:
                print(f"No results for query: {query}")
                continue
            
            # Generate answer
            generated_answer = self.generator.generate_answer(query, retrieved)
            
            # Evaluate metrics
            precision = self.evaluate_retrieval_precision(query, retrieved, ground_truth)
            mrr = self.evaluate_mean_reciprocal_rank(retrieved, ground_truth)
            faithfulness = self.evaluate_faithfulness(query, generated_answer, retrieved)
            relevance = self.evaluate_relevance(query, generated_answer)
            embedding_quality = self.evaluate_embedding_quality(retrieved)
            
            # Collect scores
            retrieval_precisions.append(precision)
            mrr_scores.append(mrr)
            faithfulness_scores.append(faithfulness)
            relevance_scores.append(relevance)
            embedding_quality_scores.append(embedding_quality)
            
            # Store evaluation
            evaluation = {
                "query": query,
                "retrieved_products": [
                    {
                        "product_id": p["product_id"],
                        "title": p["title"],
                        "similarity_score": p.get("similarity_score", 0),
                    }
                    for p in retrieved[:5]
                ],
                "generated_answer": generated_answer,
                "metrics": {
                    "retrieval_precision": precision,
                    "mean_reciprocal_rank": mrr,
                    "faithfulness": faithfulness,
                    "relevance": relevance,
                    "embedding_quality": embedding_quality,
                }
            }
            results["evaluations"].append(evaluation)
            
            print(f"✅ Evaluated: {query}")
        
        # Calculate summary statistics
        if retrieval_precisions:
            results["summary"] = {
                "total_queries_evaluated": len(test_queries),
                "avg_retrieval_precision": sum(retrieval_precisions) / len(retrieval_precisions),
                "avg_mean_reciprocal_rank": sum(mrr_scores) / len(mrr_scores),
                "avg_faithfulness": sum(faithfulness_scores) / len(faithfulness_scores),
                "avg_relevance": sum(relevance_scores) / len(relevance_scores),
                "avg_embedding_quality": sum(embedding_quality_scores) / len(embedding_quality_scores),
            }
        
        return results


def generate_eval_report(eval_results: Dict) -> str:
    """
    Generate a markdown report from evaluation results.
    
    Args:
        eval_results: Dictionary of evaluation results
        
    Returns:
        Markdown formatted report
    """
    report = f"""# RAG Evaluation Report

**Generated:** {eval_results['timestamp']}

## Executive Summary

| Metric | Score |
|--------|-------|
| Average Retrieval Precision | {eval_results['summary'].get('avg_retrieval_precision', 0):.2%} |
| Average Mean Reciprocal Rank | {eval_results['summary'].get('avg_mean_reciprocal_rank', 0):.2%} |
| Average Faithfulness | {eval_results['summary'].get('avg_faithfulness', 0):.2f} |
| Average Relevance | {eval_results['summary'].get('avg_relevance', 0):.2f} |
| Average Embedding Quality | {eval_results['summary'].get('avg_embedding_quality', 0):.2f} |

**Total Queries Evaluated:** {eval_results['summary'].get('total_queries_evaluated', 0)}

## Evaluation Details

### Retrieval Precision
Measures whether the top-5 retrieved results are relevant to the query.
- **Score Range:** 0-1 (higher is better)
- **Interpretation:** Ratio of relevant products in retrieved results

### Mean Reciprocal Rank (MRR)
Measures the rank of the first correct product in the results.
- **Score Range:** 0-1 (higher is better)
- **Interpretation:** 1.0 if correct product is 1st, 0.5 if 2nd, 0.33 if 3rd, etc.

### Faithfulness
Evaluates whether the generated answer is grounded in the retrieved products.
- **Score Range:** 0-1 (higher is better)
- **Interpretation:** How well the answer reflects actual product information

### Relevance
Evaluates whether the generated answer addresses the user's query.
- **Score Range:** 0-1 (higher is better)
- **Interpretation:** How well the answer addresses what the user asked

### Embedding Quality
Average similarity score of retrieved results.
- **Score Range:** 0-1 (higher is better)
- **Interpretation:** Confidence in the semantic relevance of results

## Detailed Query Results

"""
    
    for i, eval_item in enumerate(eval_results['evaluations'], 1):
        report += f"""### Query {i}: "{eval_item['query']}"

**Retrieved Products:**
"""
        for j, product in enumerate(eval_item['retrieved_products'], 1):
            report += f"  {j}. {product['title']} (ID: {product['product_id']}, Score: {product['similarity_score']:.2%})\n"
        
        report += f"""
**Generated Answer:**
{eval_item['generated_answer']}

**Metrics:**
- Retrieval Precision: {eval_item['metrics']['retrieval_precision']:.2%}
- Mean Reciprocal Rank: {eval_item['metrics']['mean_reciprocal_rank']:.2%}
- Faithfulness: {eval_item['metrics']['faithfulness']:.2f}
- Relevance: {eval_item['metrics']['relevance']:.2f}
- Embedding Quality: {eval_item['metrics']['embedding_quality']:.2f}

---

"""
    
    return report


if __name__ == "__main__":
    # Test queries with ground truth annotations
    TEST_QUERIES = [
        {
            "query": "I need noise-cancelling headphones under $100 with good bass",
            "ground_truth_products": []  # Would be filled with relevant product IDs
        },
        {
            "query": "Show me a yoga mat that's thick, non-slip, and eco-friendly",
            "ground_truth_products": []
        },
        {
            "query": "Best rated coffee maker thermal carafe",
            "ground_truth_products": []
        },
        {
            "query": "A running shoe for flat feet with extra cushioning",
            "ground_truth_products": []
        },
        {
            "query": "Ergonomic desk lamp for long work-from-home sessions",
            "ground_truth_products": []
        }
    ]
    
    # Run evaluation
    evaluator = RAGEvaluator()
    results = evaluator.run_evaluation(TEST_QUERIES)
    
    # Generate report
    report = generate_eval_report(results)
    
    # Save report
    with open("eval_report.md", "w") as f:
        f.write(report)
    
    # Save detailed results
    with open("eval_results.json", "w") as f:
        json.dump(results, f, indent=2)
    
    print("\n" + "=" * 80)
    print("EVALUATION COMPLETE")
    print("=" * 80)
    print(f"Report saved to: eval_report.md")
    print(f"Raw results saved to: eval_results.json")
    print("\n" + report)
