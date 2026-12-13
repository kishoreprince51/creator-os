from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from datetime import timedelta

from app.database import get_db
from app.models import User
from app.schemas.auth import LoginRequest, UserOut, TokenResponse
from app.utils.security import verify_password, create_access_token, decode_access_token
from app.config import settings
from app.services.audit import record_audit
from app.deps import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db), request: Request = None):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User inactive")
    token = create_access_token(str(user.id))
    response.set_cookie(key="access_token", value=token, httponly=True, samesite="lax", path="/", max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)
    # audit
    # workspace
    ws_id = user.workspaces[0].id if user.workspaces else None
    if not ws_id:
        from app.models import Workspace
        ws = db.query(Workspace).filter(Workspace.owner_id == user.id).first()
        ws_id = ws.id if ws else None
    if ws_id:
        record_audit(db, str(ws_id), "user", "LOGIN", actor_id=user.id, ip_address=request.client.host if request else None)
    return {"access_token": token, "token_type": "bearer"}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("access_token", path="/")
    return {"message": "logged out"}


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return UserOut(id=str(current_user.id), email=current_user.email, full_name=current_user.full_name, role=current_user.role, is_active=current_user.is_active)
