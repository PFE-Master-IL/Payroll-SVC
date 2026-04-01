from contextlib import asynccontextmanager
from fastapi import FastAPI
import logging
import asyncio

from app.config import get_settings
from app.infrastructure.kafka_producer import publisher
from app.infrastructure.kafka_consumer import consumer
from app.command.api import router as command_router
from app.query.api import router as query_router
from app.events.employee_events import EmployeeEventHandler
from app.events.attendance_events import AttendanceEventHandler
from app.events.leave_events import LeaveEventHandler
from app.infrastructure.db import engine                  # ADD: async engine
from app.domain.models import Base                        # ADD: SQLAlchemy metadata
from confluent_kafka.admin import AdminClient, NewTopic

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

settings = get_settings()


def create_topics_sync():
    try:
        admin = AdminClient({'bootstrap.servers': settings.KAFKA_BOOTSTRAP_SERVERS})
        topic = NewTopic(settings.TOPIC_PAYROLL_EVENTS, num_partitions=3, replication_factor=1)
        result = admin.create_topics([topic])
        for topic_name, future in result.items():
            try:
                future.result()
                logger.info(f"Created topic: {topic_name}")
            except Exception as e:
                if "already exists" in str(e).lower():
                    logger.info(f"Topic already exists: {topic_name}")
                else:
                    logger.error(f"Failed to create topic {topic_name}: {e}")
        # admin.close()
    except Exception as e:
        logger.error(f"Admin client error: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Payroll Service...")

    # FIX: create all tables defined in Base.metadata if they don't exist yet.
    # Uses checkfirst=True (implicit in create_all) so re-runs on restart are safe.
    # For production, replace this block with Alembic migrations.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables verified / created")

    await asyncio.to_thread(create_topics_sync)
    await publisher.start()
    logger.info("Kafka producer started")

    consumer.register_handler(settings.TOPIC_EMPLOYEE_EVENTS,   EmployeeEventHandler.handle_employee_created)
    consumer.register_handler(settings.TOPIC_ATTENDANCE_EVENTS, AttendanceEventHandler.handle_attendance_clocked_out)
    consumer.register_handler(settings.TOPIC_LEAVE_EVENTS,      LeaveEventHandler.handle_leave_event)

    consumer_task = asyncio.create_task(consumer.start())
    logger.info("Kafka consumer started")

    yield

    logger.info("Shutting down Payroll Service...")
    await consumer.stop()
    await publisher.stop()
    consumer_task.cancel()
    try:
        await consumer_task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="Payroll Service",
    description="CQRS Payroll Management Microservice",
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(command_router, prefix=f"{settings.API_PREFIX}/commands", tags=["Payroll Commands"])
app.include_router(query_router,   prefix=f"{settings.API_PREFIX}/queries",  tags=["Payroll Queries"])


@app.get("/api/v1/payrolls/health")
async def health_check():
    return {"status": "UP", "service": settings.SERVICE_NAME}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8083)