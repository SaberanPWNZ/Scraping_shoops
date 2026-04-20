import redis

from app.core.config import settings


def get_redis(**overrides) -> redis.Redis:
    kwargs = {
        "host": settings.REDIS_HOST,
        "port": settings.REDIS_PORT,
        "db": 0,
    }
    if settings.REDIS_PASSWORD:
        kwargs["password"] = settings.REDIS_PASSWORD
    kwargs.update(overrides)
    return redis.Redis(**kwargs)
