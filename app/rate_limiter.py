import redis
from app.config import (
    RATE_LIMIT_REQUESTS,
    RATE_LIMIT_WINDOW_SECONDS,
    REDIS_URL,
)

# Short timeouts so a dead Redis server fails fast instead of hanging requests
_client = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True,
    socket_connect_timeout=1.5,
    socket_timeout=1.5,
)


def check_rate_limit(client_id: str) -> bool:
    """
    Increment and check the request counter for a client using Redis/Valkey.

    Returns:
        True if within limit, False if rate limit exceeded.
    Raises:
        redis.RedisError if Redis/Valkey is unreachable (caller fails closed with 503).
    """
    key = f"edith:rl:{client_id}"
    count = _client.incr(key)

    # Set expiry only when the window starts
    if count == 1:
        _client.expire(key, RATE_LIMIT_WINDOW_SECONDS)

    return count <= RATE_LIMIT_REQUESTS