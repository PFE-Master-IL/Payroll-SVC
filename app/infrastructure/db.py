from collections.abc import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import NullPool
from app.config import get_settings

settings = get_settings()

# Configuration du pool pour C=10 (coherent avec les services Java)
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
    # Pool configuration for C=10
    pool_size=10,           # Nombre de connexions permanentes
    max_overflow=5,         # Connexions supplementaires si besoin
    pool_timeout=30,        # Timeout d'attente de connexion
    pool_recycle=1800,      # Recyclage des connexions (30 min)
    pool_pre_ping=True      # Verifier la connexion avant utilisation
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
