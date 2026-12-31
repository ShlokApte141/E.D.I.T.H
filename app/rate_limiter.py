import redis
from app.config import RATE_LIMIT_REQUESTS, RATE_LIMIT_WINDOW_SECONDS, REDIS_URL

_client = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True,
    socket_connect_timeout=1.5,
    socket_timeout=1.5,
)

# Atomic increment + TTL guard so keys never get stuck without expiry
_RATE_LIMIT_LUA = """
local count = redis.call('INCR', KEYS[1])
if count == 1 or redis.call('TTL', KEYS[1]) == -1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return count
"""
_rate_limit_script = _client.register_script(_RATE_LIMIT_LUA)


def check_rate_limit(client_id: str) -> bool:
    """Return True if within limit, False if exceeded. Raises redis.RedisError if Redis is down."""
    key = f"edith:rl:{client_id}"
    count = int(_rate_limit_script(keys=[key], args=[RATE_LIMIT_WINDOW_SECONDS]))
    return count <= RATE_LIMIT_REQUESTS