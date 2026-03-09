from typing import Optional, List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from app.query.repository import PayrollReadRepository
from app.command.repository import PayrollWriteRepository
from app.infrastructure.cache import CacheService
import logging

logger = logging.getLogger(__name__)

class GetPayrollHandler:
    def __init__(self, db: AsyncSession, cache: CacheService):
        self.write_repo = PayrollWriteRepository(db)
        self.read_repo = PayrollReadRepository(cache)
    
    async def handle(self, payroll_id: str) -> Optional[Dict[str, Any]]:
        # Cache-aside pattern
        cached = await self.read_repo.get_by_id(payroll_id)
        if cached:
            logger.debug(f"Cache hit for payroll {payroll_id}")
            return cached
        
        # Fallback to DB
        payroll = await self.write_repo.get_by_id(payroll_id)
        if not payroll:
            return None
        
        view = {
            'id': payroll.id,
            'employee_id': payroll.employee_id,
            'period_start': str(payroll.period_start),
            'period_end': str(payroll.period_end),
            'base_salary': str(payroll.base_salary),
            'overtime_pay': str(payroll.overtime_pay),
            'bonuses': str(payroll.bonuses),
            'deductions': str(payroll.deductions),
            'tax_amount': str(payroll.tax_amount),
            'net_salary': str(payroll.net_salary),
            'status': payroll.status.value,
            'created_at': payroll.created_at.isoformat() if payroll.created_at else None,
            'updated_at': payroll.updated_at.isoformat() if payroll.updated_at else None
        }
        
        await self.read_repo.save(view)
        return view

class ListPayrollsHandler:
    def __init__(self, db: AsyncSession):
        self.write_repo = PayrollWriteRepository(db)
    
    async def handle(self, employee_id: str, page: int = 0, size: int = 20) -> List[Dict[str, Any]]:
        payrolls = await self.write_repo.list_by_employee(
            employee_id, 
            limit=size, 
            offset=page * size
        )
        
        return [
            {
                'id': p.id,
                'employee_id': p.employee_id,
                'period_start': str(p.period_start),
                'period_end': str(p.period_end),
                'net_salary': str(p.net_salary),
                'status': p.status.value
            }
            for p in payrolls
        ]