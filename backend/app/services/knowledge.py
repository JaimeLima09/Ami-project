from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.db import AsyncSessionLocal
from app.services.embedding import get_embedding
from app.services.chunker import chunk_text
from typing import List, Dict, Any
import logging

logger = logging.getLogger("ami.knowledge")

async def store_page_chunks(url: str, domain: str, text_content: str, db: AsyncSession = None):
    """
    Divide una página web en fragmentos, genera sus vectores y los almacena en PostgreSQL.
    Si db es None, abre una nueva sesión independiente para evitar conflictos de concurrencia en segundo plano.
    """
    if db is None:
        async with AsyncSessionLocal() as session:
            await _store_chunks_internal(session, url, domain, text_content)
    else:
        await _store_chunks_internal(db, url, domain, text_content)

async def _store_chunks_internal(db: AsyncSession, url: str, domain: str, text_content: str):
    chunks = chunk_text(text_content)
    if not chunks:
        logger.info(f"No se generaron chunks para almacenar de la URL: {url}")
        return
        
    logger.info(f"Almacenando {len(chunks)} chunks en pgvector para la URL: {url}")
    for chunk in chunks:
        try:
            # Obtener vector del chunk
            vector_data = await get_embedding(chunk)
            
            # Consulta SQL cruda para insertar en pgvector
            sql = text("""
                INSERT INTO knowledge_store (url, domain, chunk_content, embedding)
                VALUES (:url, :domain, :chunk_content, cast(:embedding as vector))
            """)
            await db.execute(sql, {
                "url": url,
                "domain": domain,
                "chunk_content": chunk,
                "embedding": str(vector_data)
            })
        except Exception as e:
            logger.error(f"Error guardando chunk de {url} en base vectorial: {str(e)}")
            continue
    try:
        await db.commit()
        logger.info(f"Guardado de chunks completado exitosamente para: {url}")
    except Exception as e:
        logger.error(f"Error haciendo commit de chunks de {url}: {str(e)}")
        await db.rollback()

async def retrieve_relevant_chunks(db: AsyncSession, query: str, limit: int = 4) -> List[Dict[str, Any]]:
    """
    Realiza una búsqueda semántica (distancia coseno) en PostgreSQL usando el vector de la query.
    Retorna fragmentos que superen un umbral de similitud del 65%.
    """
    try:
        query_vector = await get_embedding(query)
        # 1 - (embedding <=> :embedding) representa la similitud de coseno
        sql = text("""
            SELECT url, domain, chunk_content, (1 - (embedding <=> cast(:embedding as vector))) as similarity
            FROM knowledge_store
            WHERE (1 - (embedding <=> cast(:embedding as vector))) > 0.65
            ORDER BY embedding <=> cast(:embedding as vector)
            LIMIT :limit
        """)
        result = await db.execute(sql, {
            "embedding": str(query_vector),
            "limit": limit
        })
        
        chunks = []
        for row in result.fetchall():
            chunks.append({
                "url": row[0],
                "domain": row[1],
                "content": row[2],
                "similarity": row[3],
                "is_local_memory": True
            })
        
        logger.info(f"Búsqueda semántica para '{query}' retornó {len(chunks)} fragmentos.")
        return chunks
    except Exception as e:
        logger.error(f"Error realizando búsqueda semántica para '{query}': {str(e)}")
        return []

async def list_all_knowledge_summary(db: AsyncSession, limit: int = 15) -> List[Dict[str, Any]]:
    """
    Obtiene un resumen de las páginas y fragmentos guardados en el knowledge_store.
    """
    try:
        sql = text("""
            SELECT url, domain, chunk_content
            FROM knowledge_store
            ORDER BY id DESC
            LIMIT :limit
        """)
        result = await db.execute(sql, {"limit": limit})
        items = []
        for row in result.fetchall():
            items.append({"url": row[0], "domain": row[1], "content": row[2]})
        return items
    except Exception as e:
        logger.error(f"Error listando resumen de memoria: {str(e)}")
        return []
