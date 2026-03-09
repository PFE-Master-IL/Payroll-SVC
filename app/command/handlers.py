from decimal import Decimal
from datetime import datetime
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.models import Payroll, PayrollCreate, PayrollStatus
from app.domain.events import PayrollCalculatedEvent, BonusProcessedEvent
from app.command.repository import PayrollWriteRepository
from app.infrastructure.kafka_producer import publisher
from app.config import get_settings
import logging

logger = logging.getLogger(__name__)
settings = get_settings()

class CreatePayrollHandler:
    def __init__(self, session: AsyncSession):
        self.repo = PayrollWriteRepository(session)
    
    async def handle(self, command: PayrollCreate) -> str:
        # Check for existing payroll in same period
        existing = await self.repo.get_by_employee_period(
            command.employee_id,
            command.period_start,
            command.period_end
        )
        if existing:
            raise ValueError("Payroll already exists for this period")
        
        payroll = Payroll(
            id=str(uuid.uuid4()),
            employee_id=command.employee_id,
            period_start=command.period_start,
            period_end=command.period_end,
            base_salary=command.base_salary,
            net_salary=command.base_salary  # Initial, will be recalculated
        )
        
        created = await self.repo.create(payroll)
        logger.info(f"Created payroll {created.id} for employee {created.employee_id}")
        return created.id

class CalculatePayrollHandler:
    def __init__(self, session: AsyncSession):
        self.repo = PayrollWriteRepository(session)
    
    async def handle(self, payroll_id: str, overtime_hours: Decimal = Decimal('0'), 
                     bonus: Decimal = Decimal('0')) -> None:
        payroll = await self.repo.get_by_id(payroll_id)
        if not payroll:
            raise ValueError("Payroll not found")
        
        # Simple calculation logic (customize as needed)
        hourly_rate = payroll.base_salary / Decimal('160')  # Assuming 160h/month
        overtime_pay = overtime_hours * hourly_rate * Decimal('1.5')
        
        # Tax calculation (simplified)
        gross = payroll.base_salary + overtime_pay + bonus
        tax_rate = Decimal('0.2') if gross > 50000 else Decimal('0.1')
        tax_amount = gross * tax_rate
        
        payroll.overtime_pay = overtime_pay
        payroll.bonuses = bonus
        payroll.tax_amount = tax_amount
        payroll.net_salary = gross - tax_amount
        payroll.status = PayrollStatus.CALCULATED
        payroll.calculated_at = datetime.utcnow()
        
        await self.repo.update(payroll)
        
        # Publish event
        event = PayrollCalculatedEvent(
            payroll_id=payroll.id,
            employee_id=payroll.employee_id,
            period_start=payroll.period_start,
            period_end=payroll.period_end,
            net_salary=payroll.net_salary
        )
        await publisher.publish(settings.TOPIC_PAYROLL_EVENTS, event)
        logger.info(f"Calculated and published event for payroll {payroll_id}")

class ProcessBonusHandler:
    def __init__(self, session: AsyncSession):
        self.repo = PayrollWriteRepository(session)
    
    async def handle(self, payroll_id: str, amount: Decimal, reason: str = None):
        payroll = await self.repo.get_by_id(payroll_id)
        if not payroll:
            raise ValueError("Payroll not found")
        
        payroll.bonuses += amount
        # Recalculate net
        gross = payroll.base_salary + payroll.overtime_pay + payroll.bonuses
        payroll.net_salary = gross - payroll.tax_amount
        
        await self.repo.update(payroll)
        
        event = BonusProcessedEvent(
            payroll_id=payroll.id,
            employee_id=payroll.employee_id,
            bonus_amount=amount,
            reason=reason
        )
        await publisher.publish(settings.TOPIC_PAYROLL_EVENTS, event)