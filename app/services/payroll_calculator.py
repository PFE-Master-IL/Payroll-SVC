import logging
from decimal import Decimal
from datetime import datetime
from app.domain.models import Payroll, PayrollStatus
from app.domain.events import PayrollCalculatedEvent
from app.infrastructure.cache import CacheService
from app.infrastructure.kafka_producer import publisher
from app.config import get_settings

logger = logging.getLogger(__name__)
cache  = CacheService()
settings = get_settings()

WORKING_DAYS_PER_MONTH = Decimal("21")
OVERTIME_MULTIPLIER    = Decimal("1.5")
TAX_RATE_HIGH          = Decimal("0.20")
TAX_RATE_LOW           = Decimal("0.10")


async def calculate_payroll(
        payroll: Payroll,
        overtime_hours: Decimal = Decimal("0"),
        bonus: Decimal = Decimal("0"),
) -> Payroll:

    employee_id  = payroll.employee_id
    hourly_rate  = payroll.base_salary / (WORKING_DAYS_PER_MONTH * Decimal("8"))

    # Overtime from direct input
    overtime_pay = overtime_hours * hourly_rate * OVERTIME_MULTIPLIER

    # Overtime accumulated from attendance.events
    month_key      = payroll.period_start.strftime("%Y-%m")
    overtime_cache = await cache.get(f"overtime:{employee_id}:{month_key}")
    if overtime_cache:
        accumulated_hours = Decimal(str(overtime_cache.get("total_minutes", 0))) / Decimal("60")
        overtime_pay     += accumulated_hours * hourly_rate * OVERTIME_MULTIPLIER
        logger.info(f"Applied accumulated overtime for employee={employee_id} period={month_key}")

    # UNPAID_LEAVE deduction from leave.events
    unpaid_deduction = Decimal("0")
    leave_key        = f"leave:pending_deduction:{employee_id}"
    pending_leave    = await cache.get(leave_key)

    if pending_leave and not pending_leave.get("applied", False):
        if pending_leave.get("deduction_amount"):
            unpaid_deduction = Decimal(str(pending_leave["deduction_amount"]))
        else:
            daily_rate       = payroll.base_salary / WORKING_DAYS_PER_MONTH
            unpaid_deduction = daily_rate * Decimal(str(pending_leave.get("total_days", 0)))

        pending_leave["applied"] = True
        await cache.set(leave_key, pending_leave, expire=86400 * 90)
        logger.info(f"Applied UNPAID_LEAVE deduction={unpaid_deduction:.2f} for employee={employee_id}")

    # Tax and net
    gross      = payroll.base_salary + overtime_pay + bonus
    tax_rate   = TAX_RATE_HIGH if gross > Decimal("50000") else TAX_RATE_LOW
    tax_amount = gross * tax_rate
    net_salary = max(gross - tax_amount - unpaid_deduction, Decimal("0"))

    payroll.overtime_pay  = overtime_pay
    payroll.bonuses       = bonus
    payroll.deductions    = unpaid_deduction
    payroll.tax_amount    = tax_amount
    payroll.net_salary    = net_salary
    payroll.status        = PayrollStatus.CALCULATED
    payroll.calculated_at = datetime.utcnow()

    return payroll


async def publish_calculated_event(payroll: Payroll):
    event = PayrollCalculatedEvent(
        payroll_id=payroll.id,
        employee_id=payroll.employee_id,
        period_start=payroll.period_start,
        period_end=payroll.period_end,
        net_salary=payroll.net_salary,
    )
    await publisher.publish(settings.TOPIC_PAYROLL_EVENTS, event)
    logger.info(f"PayrollCalculated event published for payroll {payroll.id}")