from typing import Optional, List, Dict, Any
from app.infrastructure.cache import CacheService

class PayrollReadRepository:
    def __init__(self, cache: CacheService):
        self.cache = cache
    
    async def get_by_id(self, payroll_id: str) -> Optional[Dict[str, Any]]:
        return await self.cache.get(payroll_id)
    
    async def save(self, payroll_view: Dict[str, Any]):
        await self.cache.set(payroll_view['id'], payroll_view)
    
    async def delete(self, payroll_id: str):
        await self.cache.delete(payroll_id)