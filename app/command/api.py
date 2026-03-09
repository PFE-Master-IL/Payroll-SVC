from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.command.handlers import CreatePayrollHandler, CalculatePayrollHandler, ProcessBonusHandler
from app.domain.models import PayrollCreate
from app.infrastructure.db import get_db
from decimal import Decimal

router = APIRouter()

@router.post("", status_code=status.HTTP_201_CREATED)
async def create_payroll(
    command: PayrollCreate,
    db: AsyncSession = Depends(get_db)
):
    handler = CreatePayrollHandler(db)
    try:
        payroll_id = await handler.handle(command)
        return {"id": payroll_id, "message": "Payroll created successfully"}
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

@router.post("/{payroll_id}/calculate")
async def calculate_payroll(
    payroll_id: str,
    overtime_hours: Decimal = Decimal('0'),
    bonus: Decimal = Decimal('0'),
    db: AsyncSession = Depends(get_db)
):
    handler = CalculatePayrollHandler(db)
    try:
        await handler.handle(payroll_id, overtime_hours, bonus)
        return {"message": "Payroll calculated successfully"}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/{payroll_id}/bonus")
async def add_bonus(
    payroll_id: str,
    amount: Decimal,
    reason: str = None,
    db: AsyncSession = Depends(get_db)
):
    handler = ProcessBonusHandler(db)
    try:
        await handler.handle(payroll_id, amount, reason)
        return {"message": "Bonus processed successfully"}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))