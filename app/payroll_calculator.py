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

    employee_id = payroll.employee_id
    hourly_rate = payroll.base_salary / (WORKING_DAYS_PER_MONTH * Decimal("8"))

    # Overtime from direct input
    overtime_pay = overtime_hours * hourly_rate * OVERTIME_MULTIPLIER

    # Overtime accumulated from attendance.events
    month_key      = payroll.period_start.strftime("%Y-%m")
    overtime_cache = await cache.get(f"overtime:{employee_id}:{month_key}")
    if overtime_cache:
        accumulated_hours = Decimal(str(overtime_cache.get("total_minutes", 0))) / Decimal("60")
        overtime_pay     += accumulated_hours * hourly_rate * OVERTIME_MULTIPLIER
        logger.info(f"Applied accumulated overtime for employee={employee_id} period={month_key}")

    # ── UNPAID_LEAVE deductions from leave.events ────────────────────────────
    # FIX: reads from the new list-based cache written by LeaveEventHandler.
    # Old code used a single dict with an "applied" flag — a second UNPAID_LEAVE
    # approval in the same pay period would silently overwrite the first.
    # New approach: drain all unapplied entries atomically, then persist the
    # updated list so replayed events don't double-apply.

    unpaid_deduction = Decimal("0")
    daily_rate       = payroll.base_salary / WORKING_DAYS_PER_MONTH
    list_key         = f"leave:deductions:{employee_id}"
    deductions: list = await cache.get(list_key) or []

    changed = False
    for entry in deductions:
        if not entry.get("applied", False):
            days              = Decimal(str(entry.get("total_days", 0)))
            unpaid_deduction += daily_rate * days
            entry["applied"]  = True
            changed           = True
            logger.info(
                f"Applied UNPAID_LEAVE deduction of {days} days "
                f"(request {entry['leaveRequestId']}) for employee={employee_id}"
            )

    if changed:
        # Persist the "applied" flags so a retry doesn't double-deduct.
        await cache.set(list_key, deductions, expire=86400 * 90)

    # ── Tax and net ──────────────────────────────────────────────────────────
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
    # PayrollCalculatedEvent now uses Field(default_factory=datetime.utcnow)
    # so calculated_at is fresh per-instance (fixed in events.py).
    event = PayrollCalculatedEvent(
        payroll_id=payroll.id,
        employee_id=payroll.employee_id,
        period_start=payroll.period_start,
        period_end=payroll.period_end,
        net_salary=payroll.net_salary,
    )
    await publisher.publish(settings.TOPIC_PAYROLL_EVENTS, event)
    logger.info(f"PayrollCalculated event published for payroll {payroll.id}")