"""
Cache Service - FastAPI Compatible & Concurrency Safe
"""

import json
import os
from typing import Optional, Dict, Any, List
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from threading import Lock

# ======================================================
# CACHE FILE MAP
# ======================================================

CACHE_FILE = {
    "rag": "Cache/rag_cache.json",
    "enhance": "Cache/enhance_cache.json",
    "deep": "Cache/deep_cache.json",
    "global_expansion": "Cache/global_expansion_cache.json",
    "shariat": "Cache/shariat_cache.json"
}

# Thread lock for safe file writes across multiple users
cache_lock = Lock()


# ======================================================
# SAFE LOAD JSON
# ======================================================

def _safe_load_json(file_path: str) -> List[Dict[str, Any]]:
    try:
        if not os.path.exists(file_path):
            return []
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


# ======================================================
# SAFE SAVE JSON
# ======================================================

def _safe_save_json(file_path: str, data: List[Dict[str, Any]]):
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


# ======================================================
# GET CACHE (Synchronous for FastAPI Threadpool)
# ======================================================

def get_cached_response(
    question: str,
    country: Optional[str],
    sector: Optional[str],
    mode: str,
    language: Optional[str] = None
) -> Optional[Dict[str, Any]]:

    cache_file = CACHE_FILE.get(mode)
    if not cache_file:
        return None

    cache = _safe_load_json(cache_file)

    if not cache:
        return None

    # --------------------------------------------------
    # FILTERING LOGIC
    # --------------------------------------------------
    if mode in ["global_expansion", "shariat"]:
        relevant_cache = cache

    elif country == "UAE":
        # UAE ignores sector matching in caching based on your save logic
        relevant_cache = [
            item for item in cache
            if item.get("mode") == mode
        ]

    else:
        # Standard country/sector matching
        relevant_cache = [
            item for item in cache
            if item.get("country") == country
            and item.get("sector") == sector
            and item.get("mode") == mode
        ]

    if not relevant_cache:
        return None

    # --------------------------------------------------
    # SIMILARITY MATCHING (TF-IDF)
    # --------------------------------------------------
    try:
        questions = [item["question"] for item in relevant_cache]

        vectorizer = TfidfVectorizer().fit_transform([question] + questions)
        vectors = vectorizer.toarray()

        # Compare input question against all cached questions
        cosine_sim = cosine_similarity([vectors[0]], vectors[1:])[0]
        max_idx = cosine_sim.argmax()

        threshold = 0.95 if country == "UAE" else 0.90

        if cosine_sim[max_idx] > threshold:
            return relevant_cache[max_idx]

    except Exception as e:
        print(f"Cache similarity error: {e}")
        return None

    return None


# ======================================================
# SAVE CACHE (Thread Safe)
# ======================================================

def save_to_cache(
    question: str,
    answer: str,
    country: Optional[str],
    sector: Optional[str],
    mode: str,
    suggestions: Optional[List[str]] = None,
    sources: Optional[List[str]] = None,
    audio_path: Optional[str] = None,
    language: Optional[str] = None
):
    cache_file = CACHE_FILE.get(mode)
    if not cache_file:
        return

    # Lock ensures two users asking questions at the exact same time 
    # don't corrupt the JSON file
    with cache_lock:
        cache = _safe_load_json(cache_file)

        # UAE special logic
        if country == "UAE":
            sector_value = None
        else:
            sector_value = sector

        cache.append({
            "question": question,
            "answer": answer,
            "country": country,
            "sector": sector_value,
            "mode": mode,
            "language": language,
            "suggestions": suggestions or [],
            "sources": sources or [],
            "audio_path": audio_path
        })

        # Limit size to prevent JSON file from becoming too large and slow
        if len(cache) > 500:
            cache.pop(0)

        _safe_save_json(cache_file, cache)