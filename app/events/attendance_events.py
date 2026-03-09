import logging
from decimal import Decimal
from datetime import datetime
from app.domain.events import AttendanceClockedOutEvent
from app.infrastructure.cache import CacheService
from app.infrastructure.kafka_producer import publisher
from app.config import get_settings

logger = logging.getLogger(__name__)
cache = CacheService()
settings = get_settings()

class AttendanceEventHandler:
    """Handle attendance events to track overtime for payroll"""
    
    @staticmethod
    async def handle_attendance_clocked_out(event_data: dict):
        try:
            event = AttendanceClockedOutEvent(**event_data)
            
            if not event.is_overtime:
                return
            
            # Accumulate overtime for the month
            month_key = event.date.strftime("%Y-%m")
            cache_key = f"overtime:{event.employee_id}:{month_key}"
            
            current = await cache.get(cache_key) or {"total_minutes": 0, "entries": []}
            current["total_minutes"] += event.overtime_duration_minutes
            current["entries"].append({
                "date": str(event.date),
                "minutes": event.overtime_duration_minutes
            })
            
            await cache.set(cache_key, current, expire=86400 * 60)  # 2 months retention
            
            logger.info(
                f"Accumulated {event.overtime_duration_minutes}min overtime "
                f"for employee {event.employee_id} in {month_key}"
            )
            
        except Exception as e:
            logger.error(f"Failed to process AttendanceClockedOut event: {e}")