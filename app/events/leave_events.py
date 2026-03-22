from datetime import date
from typing import Optional
from pydantic import BaseModel, field_validator, ConfigDict
from pydantic.alias_generators import to_camel
import logging
from decimal import Decimal
from app.infrastructure.cache import CacheService

logger = logging.getLogger(__name__)
cache = CacheService()


# ── Shared base (same as in events.py) ───────────────────────────────────────

class JavaEventBase(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )

    @staticmethod
    def _parse_localdate(v):
        if isinstance(v, list) and len(v) == 3:
            return date(v[0], v[1], v[2])
        return v


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class LeaveRequestApprovedEvent(JavaEventBase):
    # Java: leaveRequestId, employeeId, leaveType, startDate, endDate,
    #       totalDays, approvedBy
    event_type: str
    leave_request_id: str
    employee_id: str
    leave_type: str
    start_date: date
    end_date: date
    total_days: int
    approved_by: Optional[str] = None

    @field_validator("start_date", "end_date", mode="before")
    @classmethod
    def parse_date(cls, v):
        return JavaEventBase._parse_localdate(v)


class LeaveRequestCancelledEvent(JavaEventBase):
    event_type: str
    leave_request_id: str
    employee_id: str
    leave_type: str
    total_days: int
    cancellation_reason: Optional[str] = None


class LeaveRequestRejectedEvent(JavaEventBase):
    event_type: str
    leave_request_id: str
    employee_id: str
    leave_type: str
    total_days: int
    rejection_reason: Optional[str] = None


# ── Consumer handler ──────────────────────────────────────────────────────────

class LeaveEventHandler:

    @staticmethod
    async def handle_leave_event(event_data: dict):
        event_type = event_data.get("eventType", event_data.get("event_type", ""))

        if event_type == "LEAVE_REQUEST_APPROVED":
            await LeaveEventHandler._handle_approved(event_data)
        elif event_type == "LEAVE_REQUEST_CANCELLED":
            await LeaveEventHandler._handle_cancelled(event_data)
        elif event_type == "LEAVE_REQUEST_REJECTED":
            logger.info(
                f"Leave rejected for employee {event_data.get('employeeId')} "
                f"— no payroll action needed"
            )
        else:
            logger.warning(f"Unknown leave event type: {event_type}")

    @staticmethod
    async def _handle_approved(event_data: dict):
        try:
            event = LeaveRequestApprovedEvent(**event_data)

            if event.leave_type != "UNPAID_LEAVE":
                logger.info(
                    f"Leave approved ({event.leave_type}) for employee "
                    f"{event.employee_id} — no deduction needed"
                )
                return

            list_key = f"leave:deductions:{event.employee_id}"
            deductions: list = await cache.get(list_key) or []

            ids = {d["leaveRequestId"] for d in deductions}
            if event.leave_request_id not in ids:
                deductions.append({
                    "leaveRequestId": event.leave_request_id,
                    "total_days": event.total_days,
                    "applied": False,
                })
                await cache.set(list_key, deductions, expire=86400 * 90)
                logger.info(
                    f"Queued UNPAID_LEAVE deduction of {event.total_days} days "
                    f"for employee {event.employee_id} (request {event.leave_request_id})"
                )

        except Exception as e:
            logger.error(f"Failed to process LeaveRequestApproved event: {e}")

    @staticmethod
    async def _handle_cancelled(event_data: dict):
        try:
            event = LeaveRequestCancelledEvent(**event_data)

            if event.leave_type != "UNPAID_LEAVE":
                return

            list_key = f"leave:deductions:{event.employee_id}"
            deductions: list = await cache.get(list_key) or []

            before = len(deductions)
            deductions = [
                d for d in deductions
                if not (d["leaveRequestId"] == event.leave_request_id and not d["applied"])
            ]

            if len(deductions) < before:
                await cache.set(list_key, deductions, expire=86400 * 90)
                logger.info(
                    f"Removed pending UNPAID_LEAVE deduction for request "
                    f"{event.leave_request_id} (employee {event.employee_id})"
                )
            else:
                logger.warning(
                    f"Cancellation received for {event.leave_request_id} but deduction "
                    f"was already applied — manual payroll correction required"
                )

        except Exception as e:
            logger.error(f"Failed to process LeaveRequestCancelled event: {e}")