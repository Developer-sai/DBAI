"""Causal Chain Analysis REST API endpoints."""
import logging
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from .service import run_causal_chain_analysis

logger = logging.getLogger("dbai.causal_chain")

router = APIRouter(prefix="/causal-chain", tags=["causal-chain"])

# In-memory + MongoDB persistence for analysis history
_analysis_history_manager = None


def init_causal_chain_manager(mongodb_url: str, mongodb_db: str):
    """Initialize the MongoDB collection for causal chain history."""
    global _analysis_history_manager
    from ...utils.mongodb_memory import MongoDBMemoryManager
    # Reuse a lightweight mongo client for the analyses collection
    try:
        from motor.motor_asyncio import AsyncIOMotorClient
        _analysis_history_manager = AsyncIOMotorClient(
            mongodb_url, serverSelectionTimeoutMS=5000
        )[mongodb_db]["causal_chain_analyses"]
        logger.info("Causal chain history manager initialized.")
    except Exception as e:
        logger.warning(f"Causal chain MongoDB init failed: {e}")
        _analysis_history_manager = None


# ── Request / Response models ─────────────────────────────────────────────────

class TimeRange(BaseModel):
    start: Optional[str] = None
    end: Optional[str] = None
    column: Optional[str] = "date"


class CausalChainRequest(BaseModel):
    kpi_name: str
    data_source: str          # MCP server name / table name
    time_range: Optional[TimeRange] = None
    dimensions: Optional[List[str]] = None
    user_context: Optional[str] = None  # Optional free-text context
    user_id: str


class AnalysisHistoryItem(BaseModel):
    id: str
    kpi_name: str
    data_source: str
    created_at: datetime
    urgency: Optional[str] = None
    summary: Optional[str] = None


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/analyze")
async def analyze_causal_chain(req: CausalChainRequest):
    """
    Run a full 4-step causal chain analysis:

    1. Root Cause Identification
    2. Multi-Factor Correlation Mapping
    3. Time-Series Comparison
    4. Segment Contribution Breakdown

    + Executive Summary with action recommendations.
    """
    groq_api_key = os.getenv("GROQ_API_KEY", "")
    if not groq_api_key:
        raise HTTPException(status_code=400, detail="GROQ_API_KEY not configured.")

    try:
        time_range_dict = req.time_range.model_dump() if req.time_range else None
        result = await run_causal_chain_analysis(
            kpi_name=req.kpi_name,
            data_source=req.data_source,
            time_range=time_range_dict,
            dimensions=req.dimensions,
            user_context=req.user_context,
        )

        # Persist to MongoDB history
        if _analysis_history_manager is not None:
            try:
                import uuid
                history_doc = {
                    "id": str(uuid.uuid4()),
                    "user_id": req.user_id,
                    "kpi_name": req.kpi_name,
                    "data_source": req.data_source,
                    "time_range": time_range_dict,
                    "dimensions": req.dimensions,
                    "result": result,
                    "urgency": result.get("executive_summary", {}).get("urgency", "medium"),
                    "summary": result.get("executive_summary", {}).get("summary", ""),
                    "created_at": datetime.utcnow(),
                }
                await _analysis_history_manager.insert_one(history_doc)
            except Exception as hist_err:
                logger.warning(f"Failed to save analysis history: {hist_err}")

        return result

    except Exception as e:
        logger.error(f"Causal chain analysis error: {e}")
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@router.get("/history")
async def get_analysis_history(
    user_id: str = Query(...),
    limit: int = Query(20, ge=1, le=100),
):
    """Retrieve past causal chain analyses for a user."""
    if _analysis_history_manager is None:
        return {"analyses": [], "total_count": 0}

    try:
        cursor = _analysis_history_manager.find(
            {"user_id": user_id},
            {"_id": 0, "id": 1, "kpi_name": 1, "data_source": 1,
             "created_at": 1, "urgency": 1, "summary": 1},
        ).sort("created_at", -1).limit(limit)

        docs = await cursor.to_list(length=limit)
        return {"analyses": docs, "total_count": len(docs)}
    except Exception as e:
        logger.error(f"Causal chain history error: {e}")
        return {"analyses": [], "total_count": 0}


@router.get("/history/{analysis_id}")
async def get_analysis_detail(analysis_id: str, user_id: str = Query(...)):
    """Retrieve full details of a specific causal chain analysis."""
    if _analysis_history_manager is None:
        raise HTTPException(status_code=503, detail="History not available.")

    try:
        doc = await _analysis_history_manager.find_one(
            {"id": analysis_id, "user_id": user_id}, {"_id": 0}
        )
        if not doc:
            raise HTTPException(status_code=404, detail="Analysis not found.")
        return doc
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
