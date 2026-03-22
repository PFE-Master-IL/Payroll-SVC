from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Service
    SERVICE_NAME: str = "payroll-service"
    API_PREFIX: str = "/api/v1"

    # Database (Write)
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5436/payroll_db"

    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6383          # matches docker-compose ports: "6383:6379"
    REDIS_DB: int = 0

    @property
    def REDIS_URL(self) -> str:
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    # Kafka
    KAFKA_BOOTSTRAP_SERVERS: str = "localhost:9092"
    KAFKA_CONSUMER_GROUP: str = "payroll-service-group"

    # Topics — must match exactly what other services publish to
    TOPIC_EMPLOYEE_EVENTS: str = "employee.events"
    TOPIC_ATTENDANCE_EVENTS: str = "attendance.events"
    TOPIC_PAYROLL_EVENTS: str = "payroll.events"
    TOPIC_LEAVE_EVENTS: str = "leave.events"

    class Config:
        env_file = ".env"


@lru_cache()
def get_settings() -> Settings:
    return Settings()