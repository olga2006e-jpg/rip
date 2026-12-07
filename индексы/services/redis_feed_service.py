"""
Формирование ленты в Redis.
- Для гостя и авторизованного: ключ = session_id из cookie.
- Лента = случайные 100 неповторяющихся ID published услуг.
- После просмотра 100-й карточки генерируется новая пачка из 100.
"""
import random
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.redis_client import redis_client, FEED_TTL, FEED_BATCH
from models.maintenance import maintenance


def _feed_key(session_id: str) -> str:
    return f"feed:{session_id}"


def _pos_key(session_id: str) -> str:
    return f"feed:{session_id}:pos"


async def _get_all_published_ids(db: AsyncSession) -> list[int]:
    """Возвращает все ID опубликованных услуг (для случайной выборки)."""
    stmt = select(maintenance.id).where(maintenance.status == "published")
    rows = (await db.execute(stmt)).scalars().all()
    return list(rows)


async def _generate_batch(db: AsyncSession, session_id: str) -> list[int]:
    """Генерирует новую пачку из FEED_BATCH случайных неповторяющихся ID."""
    all_ids = await _get_all_published_ids(db)
    if not all_ids:
        return []
    size = min(FEED_BATCH, len(all_ids))
    batch = random.sample(all_ids, size)

    key = _feed_key(session_id)
    pipe = redis_client.pipeline()
    pipe.delete(key)
    if batch:
        pipe.rpush(key, *[str(i) for i in batch])
        pipe.expire(key, FEED_TTL)
    # сбрасываем позицию на 0
    pipe.set(_pos_key(session_id), 0, ex=FEED_TTL)
    await pipe.execute()
    return batch


async def get_feed_ids(db: AsyncSession, session_id: str) -> list[int]:
    """Возвращает текущую пачку ID; если её нет — генерирует новую."""
    ids = await redis_client.lrange(_feed_key(session_id), 0, -1)
    if not ids:
        ids = await _generate_batch(db, session_id)
    return [int(i) for i in ids]


async def get_current_index(session_id: str) -> int:
    """Текущая позиция в ленте (0..99)."""
    val = await redis_client.get(_pos_key(session_id))
    return int(val) if val is not None else 0


async def get_next(db: AsyncSession, session_id: str, maintenance_id: int) -> dict:
    """
    Возвращает следующую карточку ленты.
    Если maintenance_id последний в пачке — генерирует новую пачку и
    возвращает первую карточку из неё.
    """
    ids = await get_feed_ids(db, session_id)
    if not ids:
        raise ValueError("Нет опубликованных услуг")

    # ищем позицию переданного id
    try:
        idx = ids.index(maintenance_id)
    except ValueError:
        idx = -1

    next_idx = idx + 1
    if next_idx >= len(ids):
        # пачка исчерпана → новая пачка из 100
        ids = await _generate_batch(db, session_id)
        next_idx = 0

    await redis_client.set(_pos_key(session_id), next_idx, ex=FEED_TTL)
    return {
        "id": ids[next_idx],
        "index": next_idx,
        "batch_size": len(ids),
    }


async def get_first(db: AsyncSession, session_id: str) -> dict:
    """Первая карточка ленты (для GET /api/feed)."""
    ids = await get_feed_ids(db, session_id)
    if not ids:
        raise ValueError("Нет опубликованных услуг")
    pos = await get_current_index(session_id)
    if pos >= len(ids):
        pos = 0
        await redis_client.set(_pos_key(session_id), 0, ex=FEED_TTL)
    return {
        "id": ids[pos],
        "index": pos,
        "batch_size": len(ids),
    }


async def reset_feed(session_id: str) -> None:
    """Полный сброс ленты (например, при logout)."""
    await redis_client.delete(_feed_key(session_id), _pos_key(session_id))


redis_feed_service = type("RedisFeedService", (), {
    "get_feed_ids": staticmethod(get_feed_ids),
    "get_current_index": staticmethod(get_current_index),
    "get_next": staticmethod(get_next),
    "get_first": staticmethod(get_first),
    "reset_feed": staticmethod(reset_feed),
})()