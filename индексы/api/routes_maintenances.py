from typing import Optional
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import get_current_user, get_current_user_optional
from db.session import get_db
from models.user import User
from models.maintenance import maintenance  # ← ДОБАВИТЬ
from schemas.maintenance import (
    LikeDto,
    maintenancePublishDto,
    maintenanceCatalogDto,
    maintenanceFeedDto,
    PaginatedMaintenanceResponse,
)
from services.maintenance_service import maintenance_service
from services.redis_feed_service import redis_feed_service

router = APIRouter(prefix="/api", tags=["maintenances"])


# --- GET список (только published) с фильтрацией И ПАГИНАЦИЕЙ ---
@router.get("/maintenances", response_model=PaginatedMaintenanceResponse)
async def list_maintenances(
    search: Optional[str] = Query(None),
    tariff_from: Optional[int] = Query(None, ge=0),
    tariff_to: Optional[int] = Query(None, ge=0),
    page: int = Query(1, ge=1, description="Номер страницы"),
    limit: int = Query(10, ge=1, le=100, description="Количество элементов на странице"),
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
):
    """Возвращает пагинированный список опубликованных услуг"""
    return await maintenance_service.list_published(
        db, user, search, tariff_from, tariff_to, page, limit
    )


# --- GET первая карточка ленты (Redis) ---
@router.get("/feed", response_model=Optional[maintenanceFeedDto])
async def get_feed(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
):
    """
    Возвращает текущую карточку ленты из Redis.
    Если ленты нет — генерирует новую пачку из 100 случайных ID.
    """
    # Берём session_id: из middleware (request.state) или из cookie, или генерируем новый
    session_id = (
        getattr(request.state, "session_id", None)
        or request.cookies.get("session_id")
        or str(uuid4())
    )

    try:
        meta = await redis_feed_service.get_first(db, session_id)
    except ValueError:
        return None

    t = await db.get(maintenance, meta["id"])
    if t is None or t.status != "published":
        # услуга могла быть удалена — пересобираем ленту
        await redis_feed_service.reset_feed(session_id)
        meta = await redis_feed_service.get_first(db, session_id)
        t = await db.get(maintenance, meta["id"])

    liked_ids = await maintenance_service._get_liked_ids(db, user)
    return maintenance_service._to_dto(t, user, liked_ids)


# --- GET следующая карточка ленты (Redis) ---
@router.get("/feed/{maintenance_id}/next", response_model=maintenanceFeedDto)
async def get_next_in_feed(
    maintenance_id: int,
    request: Request,
    next: bool = Query(True),
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
):
    """
    Возвращает следующую карточку ленты.
    Если текущая — последняя в пачке, генерирует новую пачку из 100.
    """
    session_id = (
        getattr(request.state, "session_id", None)
        or request.cookies.get("session_id")
        or str(uuid4())
    )

    try:
        meta = await redis_feed_service.get_next(db, session_id, maintenance_id)
    except ValueError:
        raise HTTPException(404, "Лента пуста")

    t = await db.get(maintenance, meta["id"])
    if t is None or t.status != "published":
        await redis_feed_service.reset_feed(session_id)
        meta = await redis_feed_service.get_first(db, session_id)
        t = await db.get(maintenance, meta["id"])

    liked_ids = await maintenance_service._get_liked_ids(db, user)
    return maintenance_service._to_dto(t, user, liked_ids)


# --- GET черновик текущего пользователя (без id) ---
@router.get("/drafts", response_model=Optional[maintenanceCatalogDto])
async def get_draft(
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user_optional),
):
    return await maintenance_service.get_draft(db, user)


# --- POST создать черновик + загрузка файлов в MinIO ---
@router.post("/maintenances", response_model=maintenanceCatalogDto)
async def create_maintenance(
    title: str = Form(..., min_length=3, max_length=100),
    image: Optional[UploadFile] = File(None),
    video: Optional[UploadFile] = File(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if image is None and video is None:
        raise HTTPException(400, "Нужно приложить хотя бы один файл")

    return await maintenance_service.create_draft(db, user, title, image, video)


# --- PUT публикация (смена статуса draft -> published) ---
@router.put(
    "/maintenances/{maintenance_id}/publish",
    response_model=maintenanceCatalogDto,
)
async def publish_maintenance(
    maintenance_id: int,
    dto: maintenancePublishDto,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await maintenance_service.publish(db, user, maintenance_id, dto)


# --- DELETE soft delete (status = deleted), только свои ---
@router.delete("/maintenances/{maintenance_id}")
async def delete_maintenance(
    maintenance_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await maintenance_service.soft_delete(db, user, maintenance_id)
    return {
        "message": f"maintenance {maintenance_id} deleted",
    }


# --- POST like 0/1 ---
@router.post("/maintenances/{maintenance_id}/like")
async def like_maintenance(
    maintenance_id: int,
    dto: LikeDto,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return await maintenance_service.toggle_like(db, user, maintenance_id, dto.value)