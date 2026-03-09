from datetime import datetime, date
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel

class PayrollCalculatedEvent(BaseModel):
    event_type: str = "PayrollCalculated"
    payroll_id: str
    employee_id: str
    period_start: date
    period_end: date
    net_salary: Decimal
    calculated_at: datetime = datetime.utcnow()

class PayrollPaidEvent(BaseModel):
    event_type: str = "PayrollPaid"
    payroll_id: str
    employee_id: str
    paid_amount: Decimal
    paid_at: datetime = datetime.utcnow()

class BonusProcessedEvent(BaseModel):
    event_type: str = "BonusProcessed"
    payroll_id: str
    employee_id: str
    bonus_amount: Decimal
    reason: Optional[str]
    processed_at: datetime = datetime.utcnow()

# Incoming events (Payroll Service consumes)
class EmployeeCreatedEvent(BaseModel):
    event_type: str = "EmployeeCreated"
    employee_id: str
    first_name: str
    last_name: str
    email: str
    base_salary: Decimal
    hire_date: date

class EmployeeUpdatedEvent(BaseModel):
    event_type: str = "EmployeeUpdated"
    employee_id: str
    base_salary: Optional[Decimal] = None
    department: Optional[str] = None

class AttendanceClockedOutEvent(BaseModel):
    event_type: str = "AttendanceClockedOut"
    attendance_id: str
    employee_id: str
    date: date
    work_duration_minutes: int
    is_overtime: bool
    overtime_duration_minutes: int