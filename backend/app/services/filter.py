from urllib.parse import urlparse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models import SourceClassification
import logging

logger = logging.getLogger("ami.filter")

def extract_domain(url: str) -> str:
    """
    Extrae el dominio base de una URL, eliminando el prefijo 'www.' si existe.
    """
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        if domain.startswith("www."):
            domain = domain[4:]
        return domain
    except Exception as e:
        logger.error(f"Error extrayendo dominio de la URL {url}: {str(e)}")
        return ""

async def get_domain_trust_level(db: AsyncSession, domain: str) -> int:
    """
    Consulta la base de datos para obtener el nivel de confianza de un dominio.
    Realiza una búsqueda jerárquica/recursiva si el subdominio no existe.
    Por ejemplo, para 'docs.python.org':
      1. Busca 'docs.python.org'
      2. Si no existe, busca 'python.org'
      3. Si no existe, detiene la búsqueda.
    """
    parts = domain.split(".")
    
    # Buscamos desde el nivel más específico hasta el más general (mínimo 2 partes, ej. 'domain.com')
    for i in range(len(parts) - 1):
        current_domain = ".".join(parts[i:])
        stmt = select(SourceClassification).where(SourceClassification.domain == current_domain)
        result = await db.execute(stmt)
        record = result.scalars().first()
        
        if record:
            return record.trust_level
            
    # Si no se encuentra en la base de datos
    return 0

async def register_domain(db: AsyncSession, domain: str) -> int:
    """
    Registra un dominio nuevo en la base de datos con Nivel 2 (Neutral) por defecto.
    """
    try:
        new_source = SourceClassification(
            domain=domain,
            trust_level=2,
            description="Clasificado automáticamente por primera búsqueda"
        )
        db.add(new_source)
        await db.commit()
        await db.refresh(new_source)
        logger.info(f"Dominio nuevo registrado automáticamente: {domain} (Nivel 2)")
        return 2
    except Exception as e:
        logger.error(f"Error registrando el dominio {domain}: {str(e)}")
        await db.rollback()
        return 2 # Retornamos 2 por defecto incluso si falla el registro

async def filter_urls(db: AsyncSession, urls: list) -> dict:
    """
    Filtra una lista de URLs según el nivel de confianza de sus dominios en PostgreSQL.
    Descarta las de Nivel 3.
    Retorna un diccionario con:
      - 'allowed': lista de URLs aprobadas (Nivel 1 y 2).
      - 'blocked': lista de URLs bloqueadas (Nivel 3).
      - 'metadata': desglose del nivel de cada dominio evaluado.
    """
    allowed_urls = []
    blocked_urls = []
    metadata = {}

    for url in urls:
        domain = extract_domain(url)
        if not domain:
            continue

        # Obtener nivel de confianza
        trust_level = await get_domain_trust_level(db, domain)

        # Si el dominio es nuevo (trust_level = 0), se registra como Nivel 2
        if trust_level == 0:
            trust_level = await register_domain(db, domain)

        metadata[url] = {
            "domain": domain,
            "trust_level": trust_level
        }

        if trust_level == 3:
            blocked_urls.append(url)
        else:
            allowed_urls.append(url)

    return {
        "allowed": allowed_urls,
        "blocked": blocked_urls,
        "metadata": metadata
    }
