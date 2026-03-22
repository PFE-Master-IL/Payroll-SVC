from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from app.query.handlers import GetPayrollHandler, ListPayrollsHandler
from app.infrastructure.db import get_db
from app.infrastructure.cache import CacheService, get_cache

router = APIRouter()


@router.get("/{payroll_id}")
async def get_payroll(
        payroll_id: str,
        db: AsyncSession = Depends(get_db),
        cache: CacheService = Depends(get_cache)
):
    handler = GetPayrollHandler(db, cache)
    result = await handler.handle(payroll_id)
    if not result:
        raise HTTPException(status_code=404, detail="Payroll not found")
    return result


@router.get("")
async def list_payrolls(
        employee_id: Optional[str] = None,       # FIX: was `str` (required) — HR/admin need to list all payrolls
        page: int = 0,
        size: int = 20,
        db: AsyncSession = Depends(get_db)
):
    handler = ListPayrollsHandler(db)
    return await handler.handle(employee_id, page, size)
    # NOTE: ListPayrollsHandler.handle() must accept Optional[str] and skip the
    # employee_id filter when it is None, returning all payrolls paginated.