from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional

from app.database import get_db
from app.deps import get_current_user, get_workspace_id, require_boss
from app.models import BudgetPolicy, CostRecord

router = APIRouter(prefix="/budget", tags=["budget"])


class BudgetCreate(BaseModel):
    name: str
    monthly_limit_cents: int = 0
    per_project_limit_cents: Optional[int] = None
    approval_threshold_cents: Optional[int] = None
    block_paid_operations: bool = False
    block_publishing: bool = False


@router.get("/policies")
def list_policies(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(BudgetPolicy).filter(BudgetPolicy.workspace_id == workspace_id).all()
    return [{"id": str(p.id), "name": p.name, "monthly_limit_cents": p.monthly_limit_cents, "per_project_limit_cents": p.per_project_limit_cents, "approval_threshold_cents": p.approval_threshold_cents, "block_paid_operations": p.block_paid_operations, "block_publishing": p.block_publishing, "is_active": p.is_active} for p in items]


@router.post("/policies")
def create_policy(payload: BudgetCreate, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    p = BudgetPolicy(workspace_id=workspace_id, **payload.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return {"id": str(p.id), "name": p.name}


@router.get("/costs")
def list_costs(db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id)):
    items = db.query(CostRecord).filter(CostRecord.workspace_id == workspace_id).order_by(CostRecord.created_at.desc()).limit(100).all()
    return [{"id": str(c.id), "project_id": str(c.project_id) if c.project_id else None, "task_id": str(c.task_id) if c.task_id else None, "category": c.category, "amount_cents": c.amount_cents, "currency": c.currency, "is_estimate": c.is_estimate, "description": c.description, "created_at": c.created_at.isoformat() if c.created_at else None} for c in items]


@router.post("/costs")
def add_cost(payload: dict, db: Session = Depends(get_db), workspace_id: str = Depends(get_workspace_id), current_user=Depends(require_boss)):
    c = CostRecord(
        workspace_id=workspace_id,
        project_id=payload.get("project_id"),
        task_id=payload.get("task_id"),
        category=payload.get("category", "misc"),
        amount_cents=payload.get("amount_cents", 0),
        currency=payload.get("currency", "USD"),
        is_estimate=payload.get("is_estimate", True),
        description=payload.get("description"),
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": str(c.id)}
