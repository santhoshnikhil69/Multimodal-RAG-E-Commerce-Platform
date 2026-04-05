"""Configuration management for RAG application."""

import os


def _load_dotenv_file(path: str = ".env") -> None:
    """Load key=value pairs from a local .env file without extra dependencies."""
    if not os.path.exists(path):
        return

    with open(path, "r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue

            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv_file()


class Settings:
    """Application settings."""
    
    # API Configuration
    API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
    API_PORT: int = int(os.getenv("API_PORT", 8000))
    API_TITLE: str = "Multimodal RAG API"
    API_VERSION: str = "1.0.0"
    
    # Database Configuration
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "sqlite:///./products.db"
    )
    
    # Vector Store Configuration
    CHROMA_PERSIST_DIR: str = os.getenv("CHROMA_PERSIST_DIR", "./chroma_data")
    
    # Google Gemini Configuration
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_EMBEDDING_MODEL: str = "models/text-embedding-004"
    GEMINI_GENERATION_MODEL: str = "gemini-1.5-flash"
    
    # Application Configuration
    UPLOAD_DIR: str = "./uploads"
    EXPORTS_DIR: str = "./exports"
    
    # Embedding Configuration
    EMBEDDING_DIMENSION: int = 768
    VECTOR_SEARCH_K: int = 5
    
    # Validation
    MIN_DESCRIPTION_SENTENCES: int = 3
    MIN_FEATURES: int = 3
    
    @classmethod
    def validate(cls) -> bool:
        """Validate configuration."""
        if not cls.GEMINI_API_KEY:
            print("WARNING: GEMINI_API_KEY not set. Set it via environment variable or .env file")
            return False
        return True


# Create settings instance
settings = Settings()

# Validate on import
if not settings.validate():
    print("WARNING: Using demo mode without Gemini API. Embeddings will be placeholder.")
