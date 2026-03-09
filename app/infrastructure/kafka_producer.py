import json
from aiokafka import AIOKafkaProducer
from typing import Any
from app.config import get_settings

settings = get_settings()

class EventPublisher:
    def __init__(self):
        self.producer: AIOKafkaProducer = None
    
    async def start(self):
        self.producer = AIOKafkaProducer(
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
            value_serializer=lambda v: json.dumps(v, default=str).encode('utf-8')
        )
        await self.producer.start()
    
    async def stop(self):
        if self.producer:
            await self.producer.stop()
    
    async def publish(self, topic: str, event: Any):
        if not self.producer:
            raise RuntimeError("Producer not started")
        
        await self.producer.send(
            topic,
            key=event.employee_id.encode() if hasattr(event, 'employee_id') else None,
            value=event.model_dump()
        )

publisher = EventPublisher()