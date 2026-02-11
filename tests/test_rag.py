import sys
import logging
from pathlib import Path
import shutil

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from src.rag_engine import RagEngine
from src.utils import DATA_DIR

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("TestRAG")

def test_rag():
    logger.info("Starting RAG Test (Numpy)...")
    
    # Clean up previous test data if exists
    rag_dir = DATA_DIR / "rag_db"
    if rag_dir.exists():
        shutil.rmtree(rag_dir)
    
    # Initialize Engine
    rag = RagEngine()
    
    # Dummy Data
    meeting_id = "meeting_20231027_test"
    transcript = (
        "Project A is proceeding well. We need to hire more engineers for the backend team. "
        "The deadline is next Friday. The budget was approved by the CEO yesterday. "
        "We should switch to PostgreSQL for the database."
    )
    metadata = {"date": "2023-10-27", "title": "Weekly Sync"}

    # Index
    logger.info("Indexing transcript...")
    rag.index_meeting(meeting_id, transcript, metadata)
    
    # Search
    query = "What about the database?"
    logger.info(f"Querying: '{query}'")
    results = rag.search(query, n_results=2)
    
    logger.info("Results:")
    for r in results:
        logger.info(f" - {r['text']} (Score: {r['distance']:.4f})")

    # Another Query
    query2 = "hiring plan"
    logger.info(f"Querying: '{query2}'")
    results2 = rag.search(query2, n_results=1)
    for r in results2:
        logger.info(f" - {r['text']} (Score: {r['distance']:.4f})")

if __name__ == "__main__":
    test_rag()
