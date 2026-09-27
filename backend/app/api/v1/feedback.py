import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.db.database import get_db
from backend.app.db.models import ModelFeedback
from backend.app.api.v1.auth import get_current_user
from backend.app.core.security import TokenPayload

router = APIRouter(prefix="/feedback", tags=["Feedback"])

class FeedbackSubmitRequest(BaseModel):
    investigation_id: str = Field(..., max_length=64)
    evidence_id: str = Field(..., max_length=64)
    rating: int = Field(..., ge=1, le=5)
    thumbs_up: bool
    commentary: Optional[str] = Field(default=None, max_length=1000)

@router.post("/submit")
async def submit_feedback(
    req: FeedbackSubmitRequest,
    current_user: TokenPayload = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    feedback = ModelFeedback(
        feedback_id=f"FDB-{uuid.uuid4().hex[:8].upper()}",
        investigation_id=req.investigation_id,
        evidence_id=req.evidence_id,
        user_id=current_user.sub,
        rating=req.rating,
        thumbs_up=req.thumbs_up,
        commentary=req.commentary
    )
    db.add(feedback)
    await db.commit()
    await db.refresh(feedback)
    return {
        "status": "SUCCESS",
        "feedback_id": feedback.feedback_id
    }
