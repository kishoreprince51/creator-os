from fastapi import Depends, HTTPException, status, Request, Header
from sqlalchemy.orm import Session
from typing import Optional

from app.database import get_db
from app.models import User, Workspace, workspace_members
from app.utils.security import decode_access_token


def get_token_from_request(request: Request, authorization: Optional[str] = Header(None)) -> Optional[str]:
    # cookie first
    token = request.cookies.get("access_token")
    if token:
        return token
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()
    return None


def get_current_user(request: Request, db: Session = Depends(get_db), authorization: Optional[str] = Header(None)) -> User:
    token = get_token_from_request(request, authorization)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    user_id = decode_access_token(token)
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


def get_workspace_id(request: Request, x_workspace_id: Optional[str] = Header(None), current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> str:
    # determine workspace
    if x_workspace_id:
        # verify membership
        ws = db.query(Workspace).filter(Workspace.id == x_workspace_id).first()
        if not ws:
            raise HTTPException(status_code=404, detail="Workspace not found")
        # check membership or owner
        member = db.execute(workspace_members.select().where(
            (workspace_members.c.user_id == current_user.id) & (workspace_members.c.workspace_id == ws.id)
        )).first()
        if not member and ws.owner_id != current_user.id and not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="No access to workspace")
        return str(ws.id)
    # default: first workspace of user
    if current_user.workspaces:
        return str(current_user.workspaces[0].id)
    # fallback: owned
    ws = db.query(Workspace).filter(Workspace.owner_id == current_user.id).first()
    if ws:
        return str(ws.id)
    raise HTTPException(status_code=400, detail="No workspace available")


def require_boss(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role not in ("boss", "admin") and not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="Boss role required")
    return current_user
