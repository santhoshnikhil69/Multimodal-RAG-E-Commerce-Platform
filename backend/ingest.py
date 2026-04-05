"""Embedding generation using Google's Gemini embedding models."""

import io
import os
from urllib.parse import urlparse
from typing import List

import requests
from PIL import Image
from google import genai
from google.genai import types

from config import _load_dotenv_file


_load_dotenv_file()


API_KEY = os.getenv("GEMINI_API_KEY", "")
CLIENT = genai.Client(api_key=API_KEY) if API_KEY else None


def fetch_image_from_url(image_url: str) -> bytes:
    """
    Fetch image bytes from URL.
    
    Args:
        image_url: URL of the image
        
    Returns:
        Image bytes, or None if fetch fails
    """
    try:
        if not image_url or not image_url.strip():
            return None

        parsed = urlparse(image_url)

        # For backend-hosted uploads, read directly from disk to avoid self-request deadlocks.
        if parsed.path.startswith("/uploads/"):
            filename = os.path.basename(parsed.path)
            local_path = os.path.join(os.path.dirname(__file__), "uploads", filename)
            if os.path.exists(local_path):
                with open(local_path, "rb") as handle:
                    return handle.read()

        response = requests.get(
            image_url,
            timeout=10,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
            },
        )
        response.raise_for_status()
        return response.content
    except Exception as e:
        print(f"Error fetching image from {image_url}: {e}")
        return None


def generate_multimodal_embedding(
    product_id: str,
    title: str,
    description: str,
    features: List[str],
    image_url: str,
    batch: bool = False,
) -> List[float]:
    """
    Generate a multimodal embedding combining text and image using text-embedding-004.
    
    Args:
        product_id: Product identifier
        title: Product title
        description: Product description
        features: List of product features
        image_url: URL to product image
        batch: If True, return placeholder for batch processing
        
    Returns:
        Embedding vector (list of floats) with dimension 768
    """
    try:
        text_content = f"""
Product: {title}

Description: {description}

Features:
{chr(10).join(f"- {feature}" for feature in features)}
"""

        if CLIENT is None:
            return [0.0] * 768

        try:
            image_bytes = fetch_image_from_url(image_url)
            if image_bytes:
                image = Image.open(io.BytesIO(image_bytes))
                mime_type = {
                    "PNG": "image/png",
                    "JPEG": "image/jpeg",
                    "JPG": "image/jpeg",
                    "WEBP": "image/webp",
                }.get((image.format or "").upper(), "image/jpeg")

                response = CLIENT.models.embed_content(
                    model="gemini-embedding-2-preview",
                    contents=[
                        types.Content(
                            parts=[
                                types.Part(text=text_content),
                                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                            ]
                        )
                    ],
                    config=types.EmbedContentConfig(output_dimensionality=768),
                )
                return response.embeddings[0].values
        except Exception as e:
            print(f"Warning: Could not include image for {product_id}: {e}")

        response = CLIENT.models.embed_content(
            model="gemini-embedding-2-preview",
            contents=[types.Content(parts=[types.Part(text=text_content)])],
            config=types.EmbedContentConfig(output_dimensionality=768),
        )

        return response.embeddings[0].values

    except Exception as e:
        print(f"Error generating embedding for {product_id}: {e}")
        # Return placeholder embedding (zeros)
        return [0.0] * 768


def batch_generate_embeddings(products: List[dict]) -> List[dict]:
    """
    Generate embeddings for multiple products in batch.
    
    Args:
        products: List of product dictionaries with title, description, features, image_url
        
    Returns:
        List of products with their embeddings
    """
    results = []
    
    for i, product in enumerate(products):
        print(f"Generating embedding {i+1}/{len(products)} for {product.get('product_id', 'unknown')}")
        
        embedding = generate_multimodal_embedding(
            product_id=product.get("product_id"),
            title=product.get("title", ""),
            description=product.get("description", ""),
            features=product.get("features", []),
            image_url=product.get("image_url", ""),
        )
        
        results.append({
            **product,
            "embedding": embedding,
        })
    
    return results
