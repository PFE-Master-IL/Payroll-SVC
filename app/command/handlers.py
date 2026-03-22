from decimal import Decimal
from datetime import datetime
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.models import Payroll, PayrollCreate, PayrollStatus
from app.domain.events import PayrollCalculatedEvent, BonusProcessedEvent
from app.command.repository import PayrollWriteRepository
from app.infrastructure.kafka_producer import publisher
from app.infrastructure.cache import CacheService
from app.payroll_calculator import calculate_payroll, publish_calculated_event
from app.config import get_settings
import logging

logger = logging.getLogger(__name__)
settings = get_settings()
cache = CacheService()


def _payroll_to_cache_dict(payroll: Payroll) -> dict:
    """Serialize a Payroll ORM object into a JSON-safe dict for Redis."""
    return {
        "id":            payroll.id,
        "employee_id":   payroll.employee_id,
        "period_start":  str(payroll.period_start),
        "period_end":    str(payroll.period_end),
        "base_salary":   str(payroll.base_salary),
        "overtime_pay":  str(payroll.overtime_pay),
        "bonuses":       str(payroll.bonuses),
        "deductions":    str(payroll.deductions),
        "tax_amount":    str(payroll.tax_amount),
        "net_salary":    str(payroll.net_salary),
        "status":        payroll.status.value if payroll.status else None,
        "created_at":    payroll.created_at.isoformat() if payroll.created_at else None,
        "updated_at":    payroll.updated_at.isoformat() if payroll.updated_at else None,
        "calculated_at": payroll.calculated_at.isoformat() if payroll.calculated_at else None,
        "paid_at":       payroll.paid_at.isoformat() if payroll.paid_at else None,
    }


class CreatePayrollHandler:
    def __init__(self, session: AsyncSession):
        self.repo = PayrollWriteRepository(session)

    async def handle(self, command: PayrollCreate) -> str:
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
            overtime_pay=Decimal("0"),
            bonuses=Decimal("0"),
            deductions=Decimal("0"),
            tax_amount=Decimal("0"),
            net_salary=command.base_salary,
            status=PayrollStatus.DRAFT,
        )

        created = await self.repo.create(payroll)

        # FIX: write to Redis so GET /queries/{id} returns fresh data immediately
        await cache.set(created.id, _payroll_to_cache_dict(created), expire=86400)

        logger.info(f"Created payroll {created.id} for employee {created.employee_id}")
        return created.id


class CalculatePayrollHandler:
    def __init__(self, session: AsyncSession):
        self.repo = PayrollWriteRepository(session)

    async def handle(
            self,
            payroll_id: str,
            overtime_hours: Decimal = Decimal("0"),
            bonus: Decimal = Decimal("0"),
    ) -> None:
        payroll = await self.repo.get_by_id(payroll_id)
        if not payroll:
            raise ValueError("Payroll not found")

        # FIX: delegate to payroll_calculator.py which applies:
        payroll = await calculate_payroll(payroll, overtime_hours, bonus)

        await self.repo.update(payroll)

        # FIX: invalidate then rewrite Redis cache so reads see updated values
        await cache.set(payroll.id, _payroll_to_cache_dict(payroll), expire=86400)

        await publish_calculated_event(payroll)
        logger.info(f"Calculated and published event for payroll {payroll_id}")


class ProcessBonusHandler:
    def __init__(self, session: AsyncSession):
        self.repo = PayrollWriteRepository(session)

    async def handle(self, payroll_id: str, amount: Decimal, reason: str = None):
        payroll = await self.repo.get_by_id(payroll_id)
        if not payroll:
            raise ValueError("Payroll not found")

        payroll.bonuses += amount

        # Recalculate net after bonus — keep existing tax/deductions intact
        gross          = payroll.base_salary + payroll.overtime_pay + payroll.bonuses
        tax_rate       = Decimal("0.20") if gross > Decimal("50000") else Decimal("0.10")
        payroll.tax_amount  = gross * tax_rate
        payroll.net_salary  = max(gross - payroll.tax_amount - payroll.deductions, Decimal("0"))
        payroll.updated_at  = datetime.utcnow()

        await self.repo.update(payroll)

        # FIX: update Redis cache after bonus
        await cache.set(payroll.id, _payroll_to_cache_dict(payroll), expire=86400)

        event = BonusProcessedEvent(
            payroll_id=payroll.id,
            employee_id=payroll.employee_id,
            bonus_amount=amount,
            reason=reason
        )
        await publisher.publish(settings.TOPIC_PAYROLL_EVENTS, event)
        logger.info(f"Processed bonus of {amount} for payroll {payroll_id}")