from datetime import date
from typing import Optional
from pydantic import BaseModel


class LeaveRequestApprovedEvent(BaseModel):
    eventType: str
    leaveRequestId: str
    employeeId: str
    leaveType: str
    startDate: date
    endDate: date
    totalDays: int
    approvedBy: Optional[str] = None


class LeaveRequestCancelledEvent(BaseModel):
    eventType: str
    leaveRequestId: str
    employeeId: str
    leaveType: str
    totalDays: int
    cancellationReason: Optional[str] = None


class LeaveRequestRejectedEvent(BaseModel):
    eventType: str
    leaveRequestId: str
    employeeId: str
    leaveType: str
    totalDays: int
    rejectionReason: Optional[str] = None