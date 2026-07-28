from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import declarative_base
from typing import AsyncGenerator
from app.config import settings

# Crear motor asíncrono de SQLAlchemy
engine = create_async_engine(
    settings.database_url,
    echo=True, # Loguea las sentencias SQL generadas (útil para desarrollo)
    future=True
)

# Creador de sesiones asíncronas
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)

# Base para los modelos declarativos de SQLAlchemy
Base = declarative_base()

# Dependencia para obtener la sesión de base de datos en endpoints FastAPI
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
