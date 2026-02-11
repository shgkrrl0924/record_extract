from fastapi import APIRouter, HTTPException
from src.vocabulary_manager import VocabularyManager
from typing import List
from pydantic import BaseModel

router = APIRouter(prefix="/settings", tags=["settings"])
vocab_manager = VocabularyManager()

class VocabularyRequest(BaseModel):
    terms: List[str]

@router.get("/vocabulary")
async def get_vocabulary():
    """Get current custom vocabulary."""
    return {"terms": vocab_manager.load_terms()}

@router.post("/vocabulary")
async def save_vocabulary(request: VocabularyRequest):
    """Update custom vocabulary."""
    try:
        vocab_manager.save_terms(request.terms)
        return {"status": "success", "count": len(request.terms)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
