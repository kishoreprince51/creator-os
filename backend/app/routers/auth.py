from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from datetime import timedelta

from app.database import get_db
from app.models import User
from app.schemas.auth import LoginRequest, UserOut, TokenResponse, SetupRequest
from app.utils.security import verify_password, create_access_token, decode_access_token, hash_password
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
    response.set_cookie(key="access_token", value=token, httponly=True, samesite="lax", secure=settings.is_production, path="/", max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)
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
def logout(response: Response, request: Request = None):
    response.delete_cookie("access_token", path="/", secure=settings.is_production, httponly=True, samesite="lax")
    return {"message": "logged out"}


def _is_loopback(request: Request) -> bool:
    host = request.client.host if request and request.client else ""
    return host in ("127.0.0.1", "::1", "localhost")


@router.post("/local")
def local_login(request: Request, db: Session = Depends(get_db)):
    """Sign in the local desktop app without a login form.

    Only allowed from this computer (loopback) and only outside production.
    """
    if settings.is_production or not settings.ALLOW_LOCAL_AUTO_LOGIN:
        raise HTTPException(status_code=403, detail="Local sign-in is disabled")
    if not _is_loopback(request):
        raise HTTPException(status_code=403, detail="Local sign-in is only available from this computer")
    user = db.query(User).filter(User.role == "boss", User.is_active == True).first()  # noqa: E712
    if not user:
        raise HTTPException(status_code=404, detail="No administrator account exists")
    token = create_access_token(str(user.id))
    ws_id = user.workspaces[0].id if user.workspaces else None
    if ws_id:
        record_audit(db, str(ws_id), "user", "LOGIN_LOCAL", actor_id=user.id, ip_address=request.client.host if request.client else None)
    return {"access_token": token, "token_type": "bearer"}


@router.get("/setup/status")
def setup_status(db: Session = Depends(get_db)):
    """Public: tells client whether first-run setup is needed."""
    has_boss = db.query(User).filter(User.role == "boss").first() is not None
    return {"needs_setup": not has_boss}


@router.post("/setup")
def setup_first_admin(payload: SetupRequest, response: Response, db: Session = Depends(get_db), request: Request = None):
    """Create the first administrator only when no boss account exists. Disabled afterwards."""
    has_boss = db.query(User).filter(User.role == "boss").first() is not None
    if has_boss:
        raise HTTPException(status_code=403, detail="Setup is disabled. An administrator account already exists.")
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="Email already in use")
    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
    from app.models.base import new_uuid
    user = User(
        id=new_uuid(),
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name or "Boss",
        role="boss",
        is_active=True,
        is_superuser=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    # workspace
    from app.models import Workspace
    ws = db.query(Workspace).filter(Workspace.owner_id == user.id).first()
    if not ws:
        ws = Workspace(id=new_uuid(), name=settings.WORKSPACE_DEFAULT_NAME, slug="default", owner_id=user.id)
        db.add(ws)
        db.commit()
        db.refresh(ws)
        from app.models.user import workspace_members
        db.execute(workspace_members.insert().values(user_id=user.id, workspace_id=ws.id))
        db.commit()
        try:
            from app.services.agent_registry import seed_agents
            seed_agents(db, str(ws.id))
        except Exception:
            pass
        try:
            from app.services.creator import seed_creator_models
            seed_creator_models(db, str(ws.id))
        except Exception:
            pass
    token = create_access_token(str(user.id))
    response.set_cookie(key="access_token", value=token, httponly=True, samesite="lax", secure=settings.is_production, path="/", max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)
    return {"access_token": token, "token_type": "bearer"}


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return UserOut(id=str(current_user.id), email=current_user.email, full_name=current_user.full_name, role=current_user.role, is_active=current_user.is_active)
