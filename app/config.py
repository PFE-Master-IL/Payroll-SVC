from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    # Service
    SERVICE_NAME: str = "payroll-service"
    API_PREFIX: str = "/api/v1/payrolls"

    # Database (Write) - uses DATABASE_URL from environment or default
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5435/payroll_db"

    # Cache (Read)
    REDIS_URL: str = "redis://localhost:6381/0"

    # Kafka
    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"
    KAFKA_CONSUMER_GROUP: str = "payroll-service-group"

    # Topics
    TOPIC_EMPLOYEE_EVENTS: str = "employee-events"
    TOPIC_ATTENDANCE_EVENTS: str = "attendance-events"
    TOPIC_PAYROLL_EVENTS: str = "payroll-events"
    TOPIC_LEAVE_EVENTS: str = "leave.events"        # ADD THIS

    class Config:
        env_file = ".env"

@lru_cache()
def get_settings() -> Settings:
    return Settings()