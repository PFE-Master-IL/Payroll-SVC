import logging
from decimal import Decimal
from app.domain.events import EmployeeCreatedEvent, EmployeeUpdatedEvent
from app.infrastructure.cache import CacheService

logger = logging.getLogger(__name__)
cache = CacheService()

class EmployeeEventHandler:
    """Handle employee events to maintain local employee cache for payroll calculations"""
    
    @staticmethod
    async def handle_employee_created(event_data: dict):
        try:
            event = EmployeeCreatedEvent(**event_data)
            # Cache employee salary info for quick access during payroll calc
            await cache.set(
                f"emp:salary:{event.employee_id}",
                {
                    "base_salary": str(event.base_salary),
                    "hire_date": str(event.hire_date) if event.hire_date else None,
                    "email": event.email or "",
                    "name": f"{event.first_name or ''} {event.last_name or ''}".strip()
                },
                expire=86400 * 30  # 30 days
            )
            logger.info(f"Cached salary info for new employee {event.employee_id}")
        except Exception as e:
            logger.error(f"Failed to process EmployeeCreated event: {e}")
    
    @staticmethod
    async def handle_employee_updated(event_data: dict):
        try:
            event = EmployeeUpdatedEvent(**event_data)
            if event.base_salary:
                # Update cached salary
                key = f"emp:salary:{event.employee_id}"
                existing = await cache.get(key)
                if existing:
                    existing["base_salary"] = str(event.base_salary)
                    await cache.set(key, existing, expire=86400 * 30)
                    logger.info(f"Updated salary cache for employee {event.employee_id}")
        except Exception as e:
            logger.error(f"Failed to process EmployeeUpdated event: {e}")