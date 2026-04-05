"""Gemini generation layer for RAG answer generation."""

import os
from typing import Dict, List

from google import genai

from google.genai import types

from config import _load_dotenv_file


_load_dotenv_file()


API_KEY = os.getenv("GEMINI_API_KEY", "")
CLIENT = genai.Client(api_key=API_KEY) if API_KEY else None


class RAGGenerator:
    """Generation component using Gemini for RAG answer generation."""

    def __init__(self, model_name: str = "gemini-2.0-flash"):
        """
        Initialize generator.
        
        Args:
            model_name: Name of the Gemini model to use
        """
        self.model_name = model_name

    def generate_answer(
        self,
        query: str,
        retrieved_products: List[Dict],
    ) -> str:
        """
        Generate a natural language answer based on query and retrieved products.
        
        Args:
            query: Original user query
            retrieved_products: List of retrieved product dictionaries
            
        Returns:
            Generated answer string
        """
        if not retrieved_products:
            return "No products matched your query. Please try with different criteria."

        if CLIENT is None:
            return self._fallback_answer(query, retrieved_products)

        # Build context from retrieved products
        context = "Retrieved Products:\n\n"
        for i, product in enumerate(retrieved_products[:5], 1):
            context += f"{i}. {product['title']}\n"
            context += f"   Brand: {product['brand']}\n"
            context += f"   Price: ${product['price']}\n"
            context += f"   Rating: {product['rating']}/5.0 ({product['review_count']} reviews)\n"
            context += f"   Category: {product['category']}\n"
            context += f"   Description: {product['description']}\n"
            context += f"   Match Score: {product['similarity_score']:.2%}\n\n"

        # Create prompt for Gemini
        prompt = f"""Based on the following retrieved products, provide a helpful answer to the user's query.
Be concise, specific, and focus on recommending the best matches for their needs.

User Query: {query}

{context}

Please provide:
1. A brief answer addressing the query
2. Your top product recommendation(s) based on the user's needs
3. Key features or benefits that make it the best choice

Answer:"""

        try:
            response = CLIENT.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.2),
            )
            return response.text
        except Exception as e:
            print(f"Error generating answer with Gemini: {e}")
            # Fallback: simple formatted response
            return self._fallback_answer(query, retrieved_products)

    def _fallback_answer(self, query: str, products: List[Dict]) -> str:
        """Fallback answer generation if Gemini fails."""
        answer = f"Based on your query for '{query}':\n\n"
        
        for i, product in enumerate(products[:3], 1):
            answer += f"{i}. **{product['title']}** - ${product['price']}\n"
            answer += f"   Rating: {product['rating']}/5.0 | Match Score: {product['similarity_score']:.0%}\n"
            answer += f"   {product['description'][:150]}...\n\n"
        
        return answer

    def evaluate_answer_faithfulness(
        self,
        query: str,
        generated_answer: str,
        retrieved_products: List[Dict],
    ) -> float:
        """
        Evaluate how faithful the generated answer is to retrieved products.
        
        Args:
            query: Original query
            generated_answer: Generated answer text
            retrieved_products: Retrieved products used for generation
            
        Returns:
            Faithfulness score (0-1)
        """
        prompt = f"""Evaluate how faithfully the generated answer reflects the retrieved products.
Score from 0 (not faithful) to 1 (completely faithful).
Only include the score as a decimal number (e.g., 0.85).

Query: {query}

Retrieved Products:
{self._format_products(retrieved_products[:5])}

Generated Answer:
{generated_answer}

Faithfulness Score:"""

        if CLIENT is None:
            return 0.5

        try:
            response = CLIENT.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.0),
            )
            score_text = response.text.strip()
            
            # Extract score
            try:
                score = float(score_text)
                return max(0.0, min(1.0, score))
            except:
                return 0.5  # Default to neutral if parsing fails
        except Exception as e:
            print(f"Error evaluating faithfulness: {e}")
            return 0.5

    def evaluate_answer_relevance(
        self,
        query: str,
        generated_answer: str,
    ) -> float:
        """
        Evaluate how relevant the generated answer is to the query.
        
        Args:
            query: Original query
            generated_answer: Generated answer text
            
        Returns:
            Relevance score (0-1)
        """
        prompt = f"""Evaluate how relevant and helpful the generated answer is to the user's query.
Score from 0 (not relevant) to 1 (highly relevant).
Only include the score as a decimal number (e.g., 0.85).

Query: {query}

Generated Answer:
{generated_answer}

Relevance Score:"""

        if CLIENT is None:
            return 0.5

        try:
            response = CLIENT.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.0),
            )
            score_text = response.text.strip()
            
            try:
                score = float(score_text)
                return max(0.0, min(1.0, score))
            except:
                return 0.5
        except Exception as e:
            print(f"Error evaluating relevance: {e}")
            return 0.5

    @staticmethod
    def _format_products(products: List[Dict]) -> str:
        """Format products for prompts."""
        formatted = []
        for product in products:
            formatted.append(
                f"- {product['title']} (${product['price']}, "
                f"Rating: {product['rating']}/5.0)"
            )
        return "\n".join(formatted)
