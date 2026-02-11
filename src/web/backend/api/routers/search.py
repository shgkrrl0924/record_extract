from fastapi import APIRouter, Query
from src.rag_engine import RagEngine
from typing import List, Optional

router = APIRouter(prefix="/search", tags=["search"])

@router.get("/")
async def search_meetings(q: str = Query(..., min_length=1)):
    """Semantic search across all meeting transcripts."""
    rag = RagEngine()
    results = rag.search(q, n_results=10)
    
    # Format results for frontend
    formatted_results = []
    for res in results:
        formatted_results.append({
            "text": res["text"],
            "meeting_id": res["metadata"].get("meeting_id"),
            "date": res["metadata"].get("date"),
            "speaker": res["metadata"].get("speaker", "Unknown"),
            "score": res["distance"]
        })
        
    return formatted_results
