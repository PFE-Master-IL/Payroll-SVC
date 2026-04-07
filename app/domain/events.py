from datetime import datetime, date
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, Field, field_validator, ConfigDict
from pydantic.alias_generators import to_camel


# ── Base for ALL incoming events from Java services ───────────────────────────
# Java publishes camelCase JSON (employeeId, baseSalary, hireDate …).
# populate_by_name=True means snake_case also works in tests / local code.

class JavaEventBase(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )


# ── Outgoing events (published BY Payroll — kept as plain BaseModel) ──────────

class PayrollCalculatedEvent(BaseModel):
    event_type: str = "PayrollCalculated"
    payroll_id: str
    employee_id: str
    period_start: date
    period_end: date
    net_salary: Decimal
    calculated_at: datetime = Field(default_factory=datetime.utcnow)


class PayrollPaidEvent(BaseModel):
    event_type: str = "PayrollPaid"
    payroll_id: str
    employee_id: str
    paid_amount: Decimal
    paid_at: datetime = Field(default_factory=datetime.utcnow)


class BonusProcessedEvent(BaseModel):
    event_type: str = "BonusProcessed"
    payroll_id: str
    employee_id: str
    bonus_amount: Decimal
    reason: Optional[str]
    processed_at: datetime = Field(default_factory=datetime.utcnow)


# ── Incoming events consumed from Java services ───────────────────────────────

class EmployeeCreatedEvent(JavaEventBase):
    # Java:  employeeId, firstName, lastName, email, baseSalary, hireDate (optional)
    employee_id: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    base_salary: Decimal
    hire_date: Optional[date] = None

    @field_validator("hire_date", mode="before")
    @classmethod
    def parse_java_localdate(cls, v):
        # Java's LocalDate serializes as [year, month, day] array by default.
        if v is None:
            return None
        if isinstance(v, list) and len(v) == 3:
            return date(v[0], v[1], v[2])
        return v


class EmployeeUpdatedEvent(JavaEventBase):
    # Java:  employeeId, baseSalary (optional), department (optional)
    employee_id: str
    base_salary: Optional[Decimal] = None
    department: Optional[str] = None


class AttendanceClockedOutEvent(JavaEventBase):
    # Java:  attendanceId, employeeId, date, workDurationMinutes,
    #        isOvertime, overtimeDurationMinutes
    attendance_id: str
    employee_id: str
    date: date
    work_duration_minutes: int
    is_overtime: bool
    overtime_duration_minutes: int

    @field_validator("date", mode="before")
    @classmethod
    def parse_java_localdate(cls, v):
        if isinstance(v, list) and len(v) == 3:
            return date(v[0], v[1], v[2])
        return v