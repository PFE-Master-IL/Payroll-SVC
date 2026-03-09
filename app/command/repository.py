from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import Optional, List
from datetime import date
from app.domain.models import Payroll, PayrollStatus

class PayrollWriteRepository:
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(self, payroll: Payroll) -> Payroll:
        self.session.add(payroll)
        await self.session.flush()
        await self.session.refresh(payroll)
        return payroll
    
    async def get_by_id(self, payroll_id: str) -> Optional[Payroll]:
        result = await self.session.execute(
            select(Payroll).where(Payroll.id == payroll_id)
        )
        return result.scalar_one_or_none()
    
    async def get_by_employee_period(
        self, 
        employee_id: str, 
        period_start: date, 
        period_end: date
    ) -> Optional[Payroll]:
        result = await self.session.execute(
            select(Payroll).where(
                and_(
                    Payroll.employee_id == employee_id,
                    Payroll.period_start == period_start,
                    Payroll.period_end == period_end
                )
            )
        )
        return result.scalar_one_or_none()
    
    async def update(self, payroll: Payroll) -> Payroll:
        await self.session.flush()
        await self.session.refresh(payroll)
        return payroll
    
    async def list_by_employee(
        self, 
        employee_id: str, 
        limit: int = 20, 
        offset: int = 0
    ) -> List[Payroll]:
        result = await self.session.execute(
            select(Payroll)
            .where(Payroll.employee_id == employee_id)
            .order_by(Payroll.period_start.desc())
            .limit(limit)
            .offset(offset)
        )
        return result.scalars().all()