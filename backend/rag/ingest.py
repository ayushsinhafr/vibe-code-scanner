"""
RAG Knowledge Base Ingestion Script

This script reads all knowledge base text files, chunks them,
generates embeddings using Google Gemini API, and stores in ChromaDB.

Usage:
    python backend/rag/ingest.py

The script will:
1. Read all .txt files from backend/rag/knowledge_base/
2. Split them into chunks (~500 characters with 50 char overlap)
3. Embed each chunk using Google Gemini embedding model
4. Store in ChromaDB at backend/rag/chroma_db/
"""

import os
import sys
from pathlib import Path
from google import genai
import chromadb
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Get API key from environment
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    logger.error("GEMINI_API_KEY environment variable not set")
    sys.exit(1)


genai_client = genai.Client(api_key=API_KEY)

# Paths
KNOWLEDGE_BASE_DIR = Path(__file__).parent / "knowledge_base"
CHROMA_DB_DIR = Path(__file__).parent / "chroma_db"

# Ensure directories exist
KNOWLEDGE_BASE_DIR.mkdir(parents=True, exist_ok=True)
CHROMA_DB_DIR.mkdir(parents=True, exist_ok=True)

# ChromaDB settings
# settings = Settings(
#     chroma_db_impl="duckdb+parquet",
#     persist_directory=str(CHROMA_DB_DIR),
#     anonymized_telemetry=False,
# )

# Initialize ChromaDB client
chroma_client = chromadb.PersistentClient(path=str(CHROMA_DB_DIR))

# Collection name
COLLECTION_NAME = "owasp_knowledge"


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list:
    """
    Split text into overlapping chunks.
    
    Args:
        text: Text to chunk
        chunk_size: Target chunk size in characters
        overlap: Overlap between chunks in characters
    
    Returns:
        List of text chunks
    """
    chunks = []
    start = 0
    
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end].strip()
        
        if chunk:
            chunks.append(chunk)
        
        start = end - overlap
    
    return chunks

def embed_text(text: str) -> list:
    result = genai_client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
    )
    return result.embeddings[0].values



def ingest_knowledge_base():
    """
    Main ingestion function:
    1. Read all knowledge base files
    2. Chunk them
    3. Embed chunks
    4. Store in ChromaDB
    """
    logger.info("Starting RAG knowledge base ingestion...")
    
    # Clear existing collection if it exists
    try:
        chroma_client.delete_collection(name=COLLECTION_NAME)
        logger.info(f"Cleared existing collection: {COLLECTION_NAME}")
    except Exception as e:
        logger.info(f"No existing collection to clear (expected on first run)")
    
    # Create new collection
    collection = chroma_client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"}
    )
    logger.info(f"Created collection: {COLLECTION_NAME}")
    
    # Process each knowledge base file
    kb_files = sorted(KNOWLEDGE_BASE_DIR.glob("*.txt"))
    if not kb_files:
        logger.error(f"No .txt files found in {KNOWLEDGE_BASE_DIR}")
        return False
    
    logger.info(f"Found {len(kb_files)} knowledge base files")
    
    chunk_count = 0
    
    for file_path in kb_files:
        logger.info(f"Processing: {file_path.name}")
        
        try:
            # Read file
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
            
            # Get category from filename (e.g., a01_broken_access_control.txt -> A01)
            category = file_path.stem.split("_")[0].upper()
            
            # Chunk the content
            chunks = chunk_text(content, chunk_size=500, overlap=50)
            logger.info(f"  Created {len(chunks)} chunks from {file_path.name}")
            
            # Embed and store each chunk
            for i, chunk in enumerate(chunks):
                try:
                    # Generate embedding
                    embedding = embed_text(chunk)
                    
                    # Create unique ID
                    chunk_id = f"{file_path.stem}_chunk_{i}"
                    
                    # Add to collection
                    collection.add(
                        ids=[chunk_id],
                        embeddings=[embedding],
                        metadatas=[{
                            "source": file_path.name,
                            "category": category,
                            "chunk_index": i,
                        }],
                        documents=[chunk]  # Store full chunk for RAG retrieval
                    )
                    
                    chunk_count += 1
                    
                    if (i + 1) % 5 == 0:
                        logger.info(f"  Embedded {i + 1}/{len(chunks)} chunks")
                
                except Exception as e:
                    logger.error(f"  Error embedding chunk {i}: {e}")
                    continue
        
        except Exception as e:
            logger.error(f"Error processing {file_path.name}: {e}")
            continue
    
    logger.info(f"✅ Ingestion complete!")
    logger.info(f"   Total chunks embedded: {chunk_count}")
    logger.info(f"   ChromaDB location: {CHROMA_DB_DIR}")
    
    return True


if __name__ == "__main__":
    try:
        success = ingest_knowledge_base()
        sys.exit(0 if success else 1)
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)
