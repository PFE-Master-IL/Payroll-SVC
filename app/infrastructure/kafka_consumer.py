import json
import asyncio
from aiokafka import AIOKafkaConsumer
from typing import Callable, Dict, Any
from app.config import get_settings
import logging

logger = logging.getLogger(__name__)
settings = get_settings()

class EventConsumer:
    def __init__(self):
        self.consumer: AIOKafkaConsumer = None
        self.handlers: Dict[str, Callable] = {}
    
    def register_handler(self, topic: str, handler: Callable):
        self.handlers[topic] = handler
        logger.info(f"Registered handler for topic: {topic}")
    
    async def start(self):
        self.consumer = AIOKafkaConsumer(
            *self.handlers.keys(),
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
            group_id=settings.KAFKA_CONSUMER_GROUP,
            value_deserializer=lambda m: json.loads(m.decode('utf-8')),
            auto_offset_reset='earliest'
        )
        await self.consumer.start()
        
        try:
            async for msg in self.consumer:
                topic = msg.topic
                if topic in self.handlers:
                    try:
                        await self.handlers[topic](msg.value)
                    except Exception as e:
                        logger.error(f"Error processing message from {topic}: {e}")
        finally:
            await self.consumer.stop()
    
    async def stop(self):
        if self.consumer:
            await self.consumer.stop()

consumer = EventConsumer()