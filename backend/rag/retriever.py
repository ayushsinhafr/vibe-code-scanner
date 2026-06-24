"""
RAG Retriever Module

Provides functions to retrieve relevant context from ChromaDB
for a given security finding.

Usage:
    from backend.rag.retriever import get_relevant_context
    
    context = get_relevant_context(
        query_text="SQL injection in user ID parameter",
        n_results=3
    )
"""

import os
import sys
from pathlib import Path
from google import genai
import chromadb
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Get API key from environment
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    logger.warning("GEMINI_API_KEY not set; retriever will not work")

if API_KEY:
    genai_client = genai.Client(api_key=API_KEY)

# Paths
CHROMA_DB_DIR = Path(__file__).parent / "chroma_db"
COLLECTION_NAME = "owasp_knowledge"

from functools import lru_cache

# Initialize ChromaDB client (lazy initialization)
_client = None
_collection = None

# Cache for RAG context (same queries return same results)
@lru_cache(maxsize=128)
def _cached_embed(query_text: str):
    """Cache embedding results to avoid redundant API calls."""
    return embed_query(query_text)


def _init_rag():
    """Initialize ChromaDB connection (lazy)."""
    global _client, _collection
    
    if _collection is not None:
        return _collection
    
    try:
        if not CHROMA_DB_DIR.exists():
            logger.warning(f"ChromaDB directory not found: {CHROMA_DB_DIR}")
            logger.warning("Run: python backend/rag/ingest.py")
            return None
        
        _client = chromadb.PersistentClient(path=str(CHROMA_DB_DIR))
        _collection = _client.get_collection(name=COLLECTION_NAME)
        logger.info(f"Connected to ChromaDB collection: {COLLECTION_NAME}")
        return _collection
    
    except Exception as e:
        logger.error(f"Failed to initialize RAG: {e}")
        return None


def embed_query(query_text: str) -> list:
    if not API_KEY:
        return None
    try:
        result = genai_client.models.embed_content(
            model="gemini-embedding-001",
            contents=query_text,
        )
        return result.embeddings[0].values
    except Exception as e:
        logger.error(f"Error embedding query: {e}")
        return None


def get_relevant_context(
    query_text: str,
    n_results: int = 3,
) -> str:
    """
    Retrieve relevant knowledge base context for a security finding.
    
    Args:
        query_text: The finding description (rule_id + owasp + code snippet)
        n_results: Number of chunks to retrieve (default 3)
    
    Returns:
        String containing relevant context chunks, or empty string if RAG unavailable
    
    Example:
        >>> context = get_relevant_context(
        ...     "SQL injection in user ID parameter",
        ...     n_results=3
        ... )
        >>> print(context)
        "A03: Injection - Real CVE examples..."
    """
    try:
        # Initialize if needed
        collection = _init_rag()
        if collection is None:
            logger.warning("RAG not initialized; skipping context retrieval")
            return ""
        
        # Embed the query (cached to avoid redundant API calls)
        query_embedding = _cached_embed(query_text)
        if query_embedding is None:
            logger.warning("Failed to embed query; returning empty context")
            return ""
        
        # Query ChromaDB
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            include=["documents", "metadatas", "distances"]
        )
        
        if not results or not results["documents"] or len(results["documents"][0]) == 0:
            logger.info("No relevant context found in knowledge base")
            return ""
        
        # Format results
        context_parts = []
        for i, (doc, metadata) in enumerate(
            zip(results["documents"][0], results["metadatas"][0])
        ):
            source = metadata.get("source", "Unknown")
            category = metadata.get("category", "Unknown")
            distance = results["distances"][0][i] if "distances" in results else 0
            
            # Lower distance = more relevant (cosine similarity)
            context_parts.append(
                f"[{category}] (relevance: {1 - distance:.2%})\n{doc}..."
            )
        
        context = "\n\n---\n\n".join(context_parts)
        logger.info(f"Retrieved {len(context_parts)} relevant context chunks")
        return context
    
    except Exception as e:
        logger.error(f"Error retrieving context: {e}")
        return ""


def test_retriever():
    """Simple test to verify RAG is working."""
    logger.info("Testing RAG retriever...")
    
    test_queries = [
        "SQL injection vulnerability in database queries",
        "Hardcoded credentials and authentication bypass",
        "Cross-site scripting XSS attack",
    ]
    
    for query in test_queries:
        logger.info(f"\nTest query: {query}")
        context = get_relevant_context(query, n_results=2)
        if context:
            logger.info(f"✓ Retrieved {len(context)} characters of context")
        else:
            logger.warning("✗ No context retrieved")


if __name__ == "__main__":
    test_retriever()
