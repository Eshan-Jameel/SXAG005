"""Handles persistent vector storage using ChromaDB."""
import os
from typing import List, Dict, Any
import chromadb
from chromadb.api.models.Collection import Collection
import streamlit as st
import sys

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "memscholar_db"))
os.makedirs(DB_PATH, exist_ok=True)

@st.cache_resource
def get_db_client() -> chromadb.PersistentClient:
    """Get or create ChromaDB persistent client."""
    try:
        return chromadb.PersistentClient(path=DB_PATH)
    except Exception as e:
        print(f"[MEMORY ERROR] Failed to initialize ChromaDB client: {str(e)}", file=sys.stderr)
        raise

def get_collection() -> Collection:
    """Get or create the research memory collection."""
    try:
        return get_db_client().get_or_create_collection(name="research_memory")
    except Exception as e:
        print(f"[MEMORY ERROR] Failed to get collection: {str(e)}", file=sys.stderr)
        raise

def add_to_memory(text_chunk: str, metadata: Dict[str, Any], doc_id: str) -> bool:
    """
    Add a text chunk to persistent memory.
    Returns: True if successful, False otherwise
    """
    if not text_chunk or not text_chunk.strip():
        print(f"[MEMORY WARNING] Attempted to add empty text chunk with ID {doc_id}", file=sys.stderr)
        return False
    
    try:
        get_collection().add(
            documents=[text_chunk],
            metadatas=[metadata],
            ids=[doc_id]
        )
        return True
    except Exception as e:
        print(f"[MEMORY ERROR] Failed to add chunk {doc_id}: {str(e)}", file=sys.stderr)
        return False

def query_memory(query_text: str, n_results: int = 3) -> List[str]:
    """
    Query relevant chunks from persistent memory.
    Returns: List of matching text chunks (empty if none found)
    """
    if not query_text or not query_text.strip():
        print(f"[MEMORY WARNING] Empty query text provided", file=sys.stderr)
        return []
    
    try:
        collection = get_collection()
        count = collection.count()
        
        if count == 0:
            return []
        
        fetch_count = min(max(n_results, 1), count)
        results = collection.query(query_texts=[query_text], n_results=fetch_count)
        
        if results and results.get("documents") and results["documents"]:
            return results["documents"][0]
        return []
    except Exception as e:
        print(f"[MEMORY ERROR] Query failed for text '{query_text[:50]}...': {str(e)}", file=sys.stderr)
        return []

def clear_memory() -> bool:
    """
    Clear all memory from the database.
    Returns: True if successful, False otherwise
    """
    try:
        get_db_client().delete_collection("research_memory")
        print(f"[MEMORY INFO] Memory cleared successfully", file=sys.stderr)
        return True
    except Exception as e:
        print(f"[MEMORY ERROR] Failed to clear memory: {str(e)}", file=sys.stderr)
        return False

def get_documents_by_source(source: str) -> List[str]:
    """
    Get all documents from a specific source.
    Returns: List of document texts
    """
    if not source or not source.strip():
        print(f"[MEMORY WARNING] Empty source name provided", file=sys.stderr)
        return []
    
    try:
        results = get_collection().get(where={"source": source})
        return results.get("documents", [])
    except Exception as e:
        print(f"[MEMORY ERROR] Failed to fetch documents from source '{source}': {str(e)}", file=sys.stderr)
        return []

def get_unique_sources() -> List[str]:
    """
    Get list of unique source filenames in memory.
    Returns: Sorted list of source names
    """
    try:
        results = get_collection().get(include=["metadatas"])
        sources = set()
        for meta in results.get("metadatas", []):
            if meta and "source" in meta:
                source = meta.get("source", "").strip()
                if source:
                    sources.add(source)
        return sorted(list(sources))
    except Exception as e:
        print(f"[MEMORY ERROR] Failed to get unique sources: {str(e)}", file=sys.stderr)
        return []

def get_memory_count() -> int:
    """
    Get total number of chunks in memory.
    Returns: Integer count of stored chunks
    """
    try:
        return get_collection().count()
    except Exception as e:
        print(f"[MEMORY ERROR] Failed to get memory count: {str(e)}", file=sys.stderr)
        return 0

def get_source_stats() -> Dict[str, int]:
    """
    Get chunk count per source for diagnostics.
    Returns: Dictionary mapping source names to chunk counts
    """
    try:
        results = get_collection().get(include=["metadatas"])
        stats = {}
        for meta in results.get("metadatas", []):
            if meta and "source" in meta:
                source = meta.get("source", "Unknown")
                stats[source] = stats.get(source, 0) + 1
        return stats
    except Exception as e:
        print(f"[MEMORY ERROR] Failed to get source stats: {str(e)}", file=sys.stderr)
        return {}
