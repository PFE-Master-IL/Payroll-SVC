import logging
from decimal import Decimal
from app.events.leave_events import LeaveRequestApprovedEvent, LeaveRequestCancelledEvent
from app.infrastructure.cache import CacheService

logger = logging.getLogger(__name__)
cache  = CacheService()

DEDUCTIBLE_LEAVE_TYPES = {"UNPAID", "UNPAID_LEAVE"}
WORKING_DAYS_PER_MONTH = Decimal("21")


class LeaveEventHandler:

    @staticmethod
    async def handle_leave_event(event_data: dict):
        """Single entry point — mirrors how EmployeeEventHandler and AttendanceEventHandler work."""
        event_type = event_data.get("eventType")
        if event_type == "LEAVE_REQUEST_APPROVED":
            await LeaveEventHandler._handle_approved(event_data)
        elif event_type in ("LEAVE_REQUEST_CANCELLED", "LEAVE_REQUEST_REJECTED"):
            await LeaveEventHandler._handle_cancelled(event_data)

    @staticmethod
    async def _handle_approved(event_data: dict):
        try:
            event = LeaveRequestApprovedEvent(**event_data)

            if event.leaveType not in DEDUCTIBLE_LEAVE_TYPES:
                logger.info(f"Leave type {event.leaveType} is paid - no deduction for {event.employeeId}")
                return

            salary_info      = await cache.get(f"emp:salary:{event.employeeId}")
            deduction_amount = None

            if salary_info:
                base_salary      = Decimal(str(salary_info["base_salary"]))
                daily_rate       = base_salary / WORKING_DAYS_PER_MONTH
                deduction_amount = daily_rate * Decimal(str(event.totalDays))

            await cache.set(
                f"leave:pending_deduction:{event.employeeId}",
                {
                    "leave_id":         event.leaveRequestId,
                    "leave_type":       event.leaveType,
                    "total_days":       event.totalDays,
                    "deduction_amount": str(deduction_amount) if deduction_amount else None,
                    "applied":          False,
                },
                expire=86400 * 90
            )
            logger.info(f"Pending deduction cached: employee={event.employeeId}, days={event.totalDays}, amount={deduction_amount}")

        except Exception as e:
            logger.error(f"Failed to handle LEAVE_REQUEST_APPROVED: {e}", exc_info=True)

    @staticmethod
    async def _handle_cancelled(event_data: dict):
        try:
            event     = LeaveRequestCancelledEvent(**event_data)
            cache_key = f"leave:pending_deduction:{event.employeeId}"
            pending   = await cache.get(cache_key)

            if pending and pending.get("leave_id") == event.leaveRequestId:
                await cache.delete(cache_key)
                logger.info(f"Removed pending deduction: employee={event.employeeId}, leave={event.leaveRequestId}")

        except Exception as e:
            logger.error(f"Failed to handle leave cancellation: {e}", exc_info=True)