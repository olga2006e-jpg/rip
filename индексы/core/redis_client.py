import redis.asyncio as redis
import os

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

redis_client = redis.from_url(REDIS_URL, encoding="utf-8", decode_responses=True)

FEED_TTL = 3600          # лента живёт 1 час
FEED_BATCH = 100         # размер пачки карточек