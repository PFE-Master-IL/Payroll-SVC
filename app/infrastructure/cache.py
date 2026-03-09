import redis.asyncio as redis
import json
from typing import Optional, Any
from app.config import get_settings

settings = get_settings()

redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)

class CacheService:
    PREFIX = "payroll"
    
    @staticmethod
    def _key(entity_id: str) -> str:
        return f"{CacheService.PREFIX}:{entity_id}"
    
    @staticmethod
    async def get(payroll_id: str) -> Optional[dict]:
        data = await redis_client.get(CacheService._key(payroll_id))
        return json.loads(data) if data else None
    
    @staticmethod
    async def set(payroll_id: str, data: dict, expire: int = 3600):
        await redis_client.setex(
            CacheService._key(payroll_id), 
            expire, 
            json.dumps(data, default=str)
        )
    
    @staticmethod
    async def delete(payroll_id: str):
        await redis_client.delete(CacheService._key(payroll_id))
    
    @staticmethod
    async def close():
        await redis_client.close()

async def get_cache():
    return CacheService()