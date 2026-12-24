from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .auth_routes import require_admin, require_csrf


router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)


class StatusUpdate(BaseModel):
    status: Literal["pending", "in_progress", "resolved"]


class TagUpdate(BaseModel):
    category_id: Optional[int]


class CategoryInput(BaseModel):
    name: str = Field(min_length=1, max_length=40)


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=12, max_length=256)
    role: Literal["user", "admin"]


class RoleUpdate(BaseModel):
    role: Literal["user", "admin"]


class ActiveUpdate(BaseModel):
    is_active: bool


class PasswordReset(BaseModel):
    password: str = Field(min_length=12, max_length=256)


@router.get("/summary")
def summary(request: Request) -> dict:
    return request.app.state.database.log_summary()


@router.get("/logs")
def logs(
    request: Request,
    status: Optional[Literal["pending", "in_progress", "resolved"]] = None,
) -> dict:
    return {"logs": request.app.state.database.list_logs(status)}


@router.patch(
    "/logs/{request_id}/status",
    dependencies=[Depends(require_csrf)],
)
def update_log_status(
    request_id: str, update: StatusUpdate, request: Request
) -> dict:
    changed = request.app.state.database.update_log_status(request_id, update.status)
    if not changed:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")
    return {"status": update.status}


@router.patch(
    "/logs/{request_id}/tag",
    dependencies=[Depends(require_csrf)],
)
def update_log_tag(request_id: str, update: TagUpdate, request: Request) -> dict:
    try:
        changed = request.app.state.database.update_log_tag(
            request_id, update.category_id
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if not changed:
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")
    return {"category_id": update.category_id}


@router.get("/categories")
def categories(request: Request) -> dict:
    return {"categories": request.app.state.database.list_categories()}


@router.post(
    "/categories",
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
def create_category(category: CategoryInput, request: Request) -> dict:
    try:
        category_id = request.app.state.database.create_category(category.name)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"id": category_id, "name": category.name.strip()}


@router.patch(
    "/categories/{category_id}",
    dependencies=[Depends(require_csrf)],
)
def rename_category(category_id: int, category: CategoryInput, request: Request) -> dict:
    try:
        changed = request.app.state.database.rename_category(category_id, category.name)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if not changed:
        raise HTTPException(status_code=404, detail="Categoria não encontrada.")
    return {"id": category_id, "name": category.name.strip()}


@router.delete(
    "/categories/{category_id}",
    status_code=204,
    dependencies=[Depends(require_csrf)],
)
def delete_category(category_id: int, request: Request) -> Response:
    if not request.app.state.database.delete_category(category_id):
        raise HTTPException(status_code=404, detail="Categoria não encontrada.")
    return Response(status_code=204)


@router.get("/users")
def users(request: Request) -> dict:
    return {"users": request.app.state.database.list_users()}


@router.post(
    "/users",
    status_code=201,
    dependencies=[Depends(require_csrf)],
)
def create_user(user: UserCreate, request: Request) -> dict:
    try:
        user_id = request.app.state.auth_service.create_user(
            user.username, user.password, user.role
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return {"id": user_id, "username": user.username.strip(), "role": user.role}


@router.patch(
    "/users/{user_id}/role",
    dependencies=[Depends(require_csrf)],
)
def change_user_role(user_id: int, update: RoleUpdate, request: Request) -> dict:
    try:
        changed = request.app.state.database.update_user_access(
            user_id, role=update.role
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if not changed:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return {"id": user_id, "role": update.role}


@router.patch(
    "/users/{user_id}/active",
    dependencies=[Depends(require_csrf)],
)
def set_user_active(user_id: int, update: ActiveUpdate, request: Request) -> dict:
    try:
        changed = request.app.state.database.update_user_access(
            user_id, is_active=update.is_active
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if not changed:
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    return {"id": user_id, "is_active": update.is_active}


@router.post(
    "/users/{user_id}/password",
    dependencies=[Depends(require_csrf)],
)
def reset_user_password(
    user_id: int, update: PasswordReset, request: Request
) -> dict:
    try:
        password_hash = request.app.state.auth_service.password_hash(update.password)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if not request.app.state.database.update_user_password(user_id, password_hash):
        raise HTTPException(status_code=404, detail="Usuário não encontrado.")
    request.app.state.database.delete_user_sessions(user_id)
    return {"id": user_id, "password_updated": True}
