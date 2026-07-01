"""
memory.py — Long-Term Vector Memory for Gilli AI
=================================================
Uses ChromaDB (a local, offline vector database) plus sentence-transformers
to give Gilli a persistent, semantic memory across sessions.

WHY this is better than the old user_profile.json:
  - Old way: stores facts as "name=Paras" — only exact key lookups work.
  - New way: stores anything as text + a vector embedding so Gilli can find
             related memories even when the wording is different.

HOW it works:
  1. When you share something important, `remember()` converts it to a vector
     (a list of 384 numbers that captures meaning) and saves it in ChromaDB.
  2. Before responding, Gilli calls `get_context_for_query()` to find the
     most semantically related memories and injects them into the prompt.
  3. ChromaDB stores everything in data/memory/ — it survives restarts.

Setup:
  Run install_ai_deps.bat first. Libraries needed:
    pip install chromadb sentence-transformers
"""

from __future__ import annotations

import os
import time
from datetime import datetime
from typing import Optional

from config.settings import MEMORY_DB_PATH, ENABLE_MEMORY

# ── Lazy-loaded globals ───────────────────────────────────────────────────────
# We delay importing heavy libraries until the first call so that startup
# is fast even if the user hasn't installed these packages yet.
_chroma_client = None
_collection    = None
_embedder      = None


def _get_embedder():
    """Load sentence-transformer embedding model on first use (~23 MB download)."""
    global _embedder
    if _embedder is None:
        try:
            from sentence_transformers import SentenceTransformer
            # all-MiniLM-L6-v2: fast CPU-friendly model, 384-dim embeddings
            _embedder = SentenceTransformer("all-MiniLM-L6-v2")
            print("[Memory] Embedding model ready.")
        except ImportError:
            print("[Memory] sentence-transformers not installed. Run install_ai_deps.bat")
        except Exception as e:
            print(f"[Memory] Embedder error: {e}")
    return _embedder


def _get_collection():
    """Open (or create) the ChromaDB 'gilli_memory' collection."""
    global _chroma_client, _collection
    if _collection is None:
        try:
            import chromadb
            os.makedirs(MEMORY_DB_PATH, exist_ok=True)
            # PersistentClient saves everything to disk automatically
            _chroma_client = chromadb.PersistentClient(path=MEMORY_DB_PATH)
            _collection = _chroma_client.get_or_create_collection(
                name="gilli_memory",
                metadata={"hnsw:space": "cosine"}   # cosine similarity for text
            )
            print(f"[Memory] ChromaDB ready — {_collection.count()} memories loaded.")
        except ImportError:
            print("[Memory] chromadb not installed. Run install_ai_deps.bat")
        except Exception as e:
            print(f"[Memory] ChromaDB error: {e}")
    return _collection


# ── Public API ────────────────────────────────────────────────────────────────

def remember(text: str, category: str = "general", source: str = "user") -> bool:
    """
    Save a piece of information to long-term vector memory.

    Args:
        text:     The text to memorize (can be a sentence, paragraph, or note).
        category: Tag for filtering — 'fact', 'conversation', 'note', 'preference'.
        source:   Who provided the info — 'user', 'gilli', 'system'.

    Returns:
        True if saved successfully, False on failure.

    Example:
        remember("I love Python and hate JavaScript.", category="preference")
    """
    if not ENABLE_MEMORY:
        return False

    collection = _get_collection()
    embedder   = _get_embedder()
    if collection is None or embedder is None:
        return False

    try:
        # Create a unique ID using millisecond timestamp
        memory_id = f"mem_{int(time.time() * 1000)}"
        embedding  = embedder.encode(text).tolist()
        timestamp  = datetime.now().isoformat()

        collection.add(
            ids        = [memory_id],
            embeddings = [embedding],
            documents  = [text],
            metadatas  = [{
                "category":  category,
                "source":    source,
                "timestamp": timestamp
            }]
        )
        print(f"[Memory] Saved ({category}): {text[:70]}{'...' if len(text) > 70 else ''}")
        return True

    except Exception as e:
        print(f"[Memory] Save error: {e}")
        return False


def recall(query: str, n_results: int = 5, min_relevance: float = 0.30) -> list[dict]:
    """
    Search memory for information relevant to a query using cosine similarity.

    Args:
        query:         Natural-language search query.
        n_results:     Max number of memories to return (default 5).
        min_relevance: Minimum similarity threshold 0–1 (default 0.30).

    Returns:
        List of dicts sorted by relevance (highest first):
        [{'text': str, 'category': str, 'timestamp': str, 'relevance': float}]

    Example:
        results = recall("What do I like to code in?")
        for r in results:
            print(r['text'], r['relevance'])
    """
    if not ENABLE_MEMORY:
        return []

    collection = _get_collection()
    embedder   = _get_embedder()
    if collection is None or embedder is None or collection.count() == 0:
        return []

    try:
        query_embedding = embedder.encode(query).tolist()
        n_to_fetch = min(n_results, collection.count())

        results = collection.query(
            query_embeddings = [query_embedding],
            n_results        = n_to_fetch,
            include          = ["documents", "metadatas", "distances"]
        )

        memories = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0]
        ):
            # ChromaDB cosine distance: 0 = identical, 2 = opposite.
            # Convert to similarity 0–1.
            relevance = 1.0 - (dist / 2.0)
            if relevance >= min_relevance:
                memories.append({
                    "text":      doc,
                    "category":  meta.get("category", "general"),
                    "timestamp": meta.get("timestamp", ""),
                    "relevance": round(relevance, 3)
                })

        return sorted(memories, key=lambda x: x["relevance"], reverse=True)

    except Exception as e:
        print(f"[Memory] Recall error: {e}")
        return []


def get_context_for_query(query: str, max_chars: int = 800) -> str:
    """
    Build a plain-text context block from memories relevant to a query.
    This is injected into Gilli's system prompt so she can reference past context.

    Args:
        query:     The user's current message.
        max_chars: Max total characters of context to return.

    Returns:
        A formatted string of relevant memories, or "" if none found.
    """
    memories = recall(query, n_results=4)
    if not memories:
        return ""

    lines = ["Relevant memories from past conversations:"]
    total = 0
    for m in memories:
        line = f"- [{m['category']}] {m['text']}"
        if total + len(line) > max_chars:
            break
        lines.append(line)
        total += len(line)

    return "\n".join(lines)


def count_memories() -> int:
    """Return the total number of stored memories."""
    collection = _get_collection()
    return collection.count() if collection else 0


def clear_all_memories() -> str:
    """Delete ALL stored memories. Use with caution — cannot be undone."""
    global _collection
    try:
        import chromadb
        os.makedirs(MEMORY_DB_PATH, exist_ok=True)
        client = chromadb.PersistentClient(path=MEMORY_DB_PATH)
        client.delete_collection("gilli_memory")
        _collection = None
        return "All memories have been cleared."
    except Exception as e:
        return f"Couldn't clear memories: {e}"


# ── Quick self-test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=== Memory Module Test ===")
    print(f"Memory enabled: {ENABLE_MEMORY}")

    remember("My name is Paras and I love Python programming.", "fact")
    remember("I prefer dark mode and use VS Code as my editor.", "preference")
    remember("My birthday is in November and I like chocolate cake.", "fact")

    print(f"\nTotal memories: {count_memories()}")

    results = recall("What do I like to code in?", n_results=3)
    print("\nRecall for 'What do I like to code in?':")
    for r in results:
        print(f"  [{r['relevance']:.2f}] {r['text']}")

    ctx = get_context_for_query("Tell me about myself")
    print(f"\nContext string:\n{ctx}")
