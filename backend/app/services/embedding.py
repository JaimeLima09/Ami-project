import httpx
from typing import List
from app.config import settings
import logging

logger = logging.getLogger("ami.embedding")

# nomic-embed-text es el modelo por defecto en Ollama expuesto en el host de Windows
OLLAMA_EMBED_URL = "http://host.docker.internal:11434/api/embeddings"
EMBEDDING_MODEL = "nomic-embed-text"

async def get_embedding(text: str) -> List[float]:
    """
    Obtiene el vector (embedding) del texto provisto usando el modelo nomic-embed-text
    ejecutándose localmente en Ollama.
    """
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                OLLAMA_EMBED_URL,
                json={"model": EMBEDDING_MODEL, "prompt": text},
                timeout=15.0
            )
            if response.status_code == 200:
                data = response.json()
                return data["embedding"]
            else:
                logger.error(f"Error en Ollama Embedding: Código HTTP {response.status_code}. Detalle: {response.text}")
                raise Exception(f"Error en Ollama Embedding: HTTP {response.status_code}")
    except httpx.TimeoutException:
        logger.error(f"Timeout al conectar con Ollama Embeddings en {OLLAMA_EMBED_URL}")
        raise Exception("Timeout en servicio de embeddings local. ¿Ollama está encendido?")
    except Exception as e:
        logger.error(f"Excepción al generar embedding: {str(e)}")
        raise e
