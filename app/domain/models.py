from datetime import datetime, date
from decimal import Decimal
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
from sqlalchemy import Column, String, DateTime, Date, Numeric, Enum as SQLEnum, ForeignKey
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class PayrollStatus(str, Enum):
    DRAFT = "draft"
    CALCULATED = "calculated"
    APPROVED = "approved"
    PAID = "paid"

class Payroll(Base):
    __tablename__ = "payrolls"
    
    id = Column(String(36), primary_key=True)
    employee_id = Column(String(36), nullable=False, index=True)
    period_start = Column(Date, nullable=False)
    period_end = Column(Date, nullable=False)
    base_salary = Column(Numeric(12, 2), nullable=False)
    overtime_pay = Column(Numeric(10, 2), default=0)
    bonuses = Column(Numeric(10, 2), default=0)
    deductions = Column(Numeric(10, 2), default=0)
    tax_amount = Column(Numeric(10, 2), default=0)
    net_salary = Column(Numeric(12, 2), nullable=False)
    status = Column(SQLEnum(PayrollStatus), default=PayrollStatus.DRAFT)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    calculated_at = Column(DateTime, nullable=True)
    paid_at = Column(DateTime, nullable=True)

# Pydantic models for API
class PayrollBase(BaseModel):
    employee_id: str
    period_start: date
    period_end: date
    base_salary: Decimal = Field(..., decimal_places=2)

class PayrollCreate(PayrollBase):
    pass

class PayrollView(PayrollBase):
    id: str
    overtime_pay: Decimal
    bonuses: Decimal
    deductions: Decimal
    tax_amount: Decimal
    net_salary: Decimal
    status: PayrollStatus
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True