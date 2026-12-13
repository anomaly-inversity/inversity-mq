from redis import Redis

from app.core import config

redis = Redis(host=config.redis.host, port=config.redis.port, decode_responses=True)
