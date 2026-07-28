from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
import asyncio
import logging
import uuid
from typing import List

# Configurar logging para que se muestre en los logs del contenedor Docker
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("ami.main")

from app.db import get_db
from app.services.search import search_web
from app.services.filter import filter_urls
from app.services.scraper import scrape_url
from app.services.history import (
    create_chat_session,
    list_chat_sessions,
    get_session_messages,
    get_chat_session
)
from app.services.projects import (
    create_project,
    list_projects,
    get_project
)
from app.services.llm import generate_response_stream
from app.schemas import (
    SessionCreate,
    SessionResponse,
    MessageResponse,
    ChatRequest,
    ProjectCreate,
    ProjectResponse,
    ScheduledTaskCreate,
    ScheduledTaskResponse
)

app = FastAPI(
    title="A.M.I. Backend Orchestrator",
    description="API modular local para el asistente modular A.M.I.",
    version="1.2.0"
)

# Configurar middleware de CORS para permitir conexiones desde el Frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # Permitir todos los orígenes en desarrollo local
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    from app.db import engine, Base
    import app.models
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Añadir la columna 'images' a la tabla 'messages' si no existe
        await conn.execute(text("ALTER TABLE messages ADD COLUMN IF NOT EXISTS images JSONB;"))

@app.get("/")
def read_root():
    return {
        "message": "Bienvenido al Backend Orquestador de A.M.I. (Fase 1.2)",
        "status": "online"
    }

@app.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    """
    Verifica el estado de salud de la API y de la conexión con la base de datos PostgreSQL.
    """
    try:
        result = await db.execute(text("SELECT 1"))
        val = result.scalar()
        if val != 1:
            raise Exception("La base de datos retornó una respuesta inesperada.")
            
        seeds_result = await db.execute(text("SELECT COUNT(*) FROM source_classification"))
        seeds_count = seeds_result.scalar()

        return {
            "status": "healthy",
            "database": {
                "connection": "connected",
                "schema_seeded": seeds_count > 0,
                "total_domains": seeds_count
            }
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error de conexión con la base de datos: {str(e)}"
        )

# --- RUTAS DE PROYECTOS ---

@app.post("/projects", response_model=ProjectResponse, status_code=201)
async def api_create_project(payload: ProjectCreate, db: AsyncSession = Depends(get_db)):
    """
    Registra un nuevo proyecto en el sistema.
    """
    try:
        project = await create_project(db, name=payload.name, path=payload.path)
        return project
    except Exception as e:
        logger.error(f"Error creando proyecto: {str(e)}")
        raise HTTPException(status_code=500, detail="Error interno al crear proyecto.")

@app.get("/projects", response_model=List[ProjectResponse])
async def api_list_projects(db: AsyncSession = Depends(get_db)):
    """
    Lista todos los proyectos registrados.
    """
    try:
        projects = await list_projects(db)
        return projects
    except Exception as e:
        logger.error(f"Error listando proyectos: {str(e)}")
        raise HTTPException(status_code=500, detail="Error al listar proyectos.")

@app.delete("/projects/{project_id}")
async def api_delete_project(project_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """
    Elimina un proyecto del sistema.
    """
    try:
        project = await delete_project(db, project_id)
        return {"detail": "Proyecto eliminado."}
    except Exception as e:
        logger.error(f"Error eliminando proyecto: {str(e)}")
        raise HTTPException(status_code=500, detail="Error al eliminar el proyecto.")

# --- RUTAS DE SESIONES DE CHAT ---

@app.post("/sessions", response_model=SessionResponse, status_code=210)
async def api_create_session(payload: SessionCreate, db: AsyncSession = Depends(get_db)):
    """
    Crea una nueva sesión de conversación (chat).
    """
    try:
        session = await create_chat_session(db, title=payload.title, project_id=payload.project_id)
        return session
    except Exception as e:
        logger.error(f"Error creando sesión: {str(e)}")
        raise HTTPException(status_code=500, detail="Error interno al crear sesión de chat.")

@app.get("/sessions", response_model=List[SessionResponse])
async def api_list_sessions(db: AsyncSession = Depends(get_db)):
    """
    Lista todas las sesiones activas en la base de datos.
    """
    try:
        sessions = await list_chat_sessions(db)
        return sessions
    except Exception as e:
        logger.error(f"Error listando sesiones: {str(e)}")
        raise HTTPException(status_code=500, detail="Error al listar sesiones de chat.")

@app.delete("/sessions/{session_id}")
async def api_delete_session(session_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """
    Elimina una sesión de conversación y sus mensajes.
    """
    from app.services.history import delete_chat_session
    try:
        session = await delete_chat_session(db, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="La sesión no existe.")
        return {"detail": "Sesión eliminada con éxito."}
    except Exception as e:
        logger.error(f"Error eliminando sesión {session_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Error al eliminar la conversación.")

@app.get("/sessions/{session_id}/messages", response_model=List[MessageResponse])
async def api_get_messages(session_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """
    Recupera todo el historial de mensajes de una sesión.
    """
    session = await get_chat_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="La sesión de conversación no existe.")
    
    try:
        messages = await get_session_messages(db, session_id)
        return messages
    except Exception as e:
        logger.error(f"Error cargando mensajes de la sesión {session_id}: {str(e)}")
        raise HTTPException(status_code=500, detail="Error al recuperar el historial de mensajes.")

@app.post("/sessions/{session_id}/undo")
async def api_undo_last_message(session_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """
    Deshace los cambios en los archivos realizados por el último mensaje de la IA
    y elimina ese mensaje del historial.
    """
    from app.services.history import get_last_message, get_message_backups, delete_message
    from app.config import settings
    import httpx

    last_msg = await get_last_message(db, session_id)
    if not last_msg or last_msg.sender == 'user':
        raise HTTPException(status_code=400, detail="El último mensaje no es de AMI o no hay mensajes.")

    backups = await get_message_backups(db, last_msg.id)
    sidecar_url = settings.sidecar_url

    async with httpx.AsyncClient() as client:
        for backup in backups:
            if backup.original_content is not None:
                await client.post(f"{sidecar_url}/write_file", json={
                    "path": backup.path,
                    "content": backup.original_content
                })
            else:
                await client.post(f"{sidecar_url}/delete_file", json={
                    "path": backup.path
                })
    
    await delete_message(db, last_msg.id)
    return {"status": "success", "detail": f"Se deshicieron {len(backups)} archivos y se eliminó el mensaje."}

# --- RUTA PRINCIPAL DE CHAT CON STREAMING ---

@app.post("/sessions/{session_id}/chat")
async def api_chat_stream(
    session_id: uuid.UUID,
    payload: ChatRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Recibe un mensaje de chat, decide si requiere Function Calling (búsqueda web),
    inyecta el contexto verificado y devuelve la respuesta en streaming (SSE).
    """
    session = await get_chat_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="La sesión de conversación no existe.")

    # Retornar flujo en streaming usando Server-Sent Events (SSE)
    return StreamingResponse(
        generate_response_stream(db, session_id, payload.content, images=payload.images),
        media_type="text/event-stream"
    )

# --- ENDPOINTS DE TAREAS PROGRAMADAS (CRON & AUTOMATIONS) ---

@app.get("/tasks", response_model=List[ScheduledTaskResponse])
async def api_list_tasks(db: AsyncSession = Depends(get_db)):
    from app.services.scheduler import list_scheduled_tasks
    return await list_scheduled_tasks(db)

@app.post("/tasks", response_model=ScheduledTaskResponse, status_code=201)
async def api_create_task(payload: ScheduledTaskCreate, db: AsyncSession = Depends(get_db)):
    from app.services.scheduler import create_scheduled_task
    return await create_scheduled_task(
        db,
        description=payload.description,
        prompt=payload.prompt,
        cron_expression=payload.cron_expression,
        interval_seconds=payload.interval_seconds
    )

@app.delete("/tasks/{task_id}")
async def api_delete_task(task_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    from app.services.scheduler import delete_scheduled_task
    task = await delete_scheduled_task(db, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Tarea programada no encontrada.")
    return {"status": "success", "detail": "Tarea eliminada."}

# --- ENDPOINT DE BÚSQUEDA GLOBAL ---

@app.get("/global_search")
async def api_global_search(q: str = Query(...), db: AsyncSession = Depends(get_db)):
    from sqlalchemy import select, or_
    from app.models import Message, Session, Project
    
    query_term = f"%{q.strip()}%"
    
    # Buscar en mensajes
    stmt = select(Message).where(Message.content.ilike(query_term)).limit(20)
    res = await db.execute(stmt)
    matching_messages = res.scalars().all()
    
    results = []
    for msg in matching_messages:
        results.append({
            "type": "message",
            "session_id": str(msg.session_id),
            "sender": msg.sender,
            "snippet": msg.content[:150] + "..." if len(msg.content) > 150 else msg.content,
            "created_at": msg.created_at.isoformat()
        })
        
    return {"query": q, "count": len(results), "results": results}

from app.services.llm import pending_actions

@app.post("/sessions/{session_id}/actions/{action_id}/approve")
async def approve_action(session_id: str, action_id: str):
    if action_id in pending_actions:
        pending_actions[action_id]["status"] = "approved"
        return {"success": True, "message": "Acción aprobada"}
    raise HTTPException(status_code=404, detail="Acción no encontrada o ya procesada")

@app.post("/sessions/{session_id}/actions/{action_id}/reject")
async def reject_action(session_id: str, action_id: str):
    if action_id in pending_actions:
        pending_actions[action_id]["status"] = "rejected"
        return {"success": True, "message": "Acción rechazada"}
    raise HTTPException(status_code=404, detail="Acción no encontrada o ya procesada")

# --- ENDPOINT DE DEPURACIÓN (MANTENIDO DE LA FASE 1.1) ---

@app.get("/search-debug")
async def search_debug(
    q: str = Query(..., description="Término de búsqueda web"),
    max_results: int = Query(5, ge=1, le=10, description="Número máximo de resultados a buscar"),
    db: AsyncSession = Depends(get_db)
):
    """
    Endpoint de depuración para probar el flujo completo:
    Búsqueda -> Filtrado por base de datos -> Scraping de fuentes permitidas.
    """
    if not q.strip():
        raise HTTPException(status_code=400, detail="El parámetro de búsqueda 'q' no puede estar vacío.")

    raw_results = await search_web(q, max_results=max_results)
    if not raw_results:
        return {
            "query": q,
            "message": "No se encontraron resultados para la búsqueda.",
            "results": []
        }

    urls = [r["url"] for r in raw_results]

    filter_result = await filter_urls(db, urls)
    allowed_urls = filter_result["allowed"]
    blocked_urls = filter_result["blocked"]
    domain_meta = filter_result["metadata"]

    results_map = {r["url"]: r for r in raw_results}
    scraped_content = {}
    
    scraping_tasks = [scrape_url(url) for url in allowed_urls]
    scraping_results = await asyncio.gather(*scraping_tasks)

    for url, text_content in zip(allowed_urls, scraping_results):
        if text_content:
            scraped_content[url] = text_content

    processed_results = []
    for url, meta in domain_meta.items():
        original = results_map.get(url, {})
        processed_results.append({
            "title": original.get("title", "Sin título"),
            "url": url,
            "snippet": original.get("snippet", ""),
            "domain": meta["domain"],
            "trust_level": meta["trust_level"],
            "scraped": url in scraped_content,
            "content": scraped_content.get(url, "") if meta["trust_level"] != 3 else "[BLOQUEADO POR FILTRADO DE VERDAD]"
        })

    return {
        "query": q,
        "summary": {
            "total_found": len(raw_results),
            "allowed_count": len(allowed_urls),
            "blocked_count": len(blocked_urls)
        },
        "details": {
            "allowed_urls": allowed_urls,
            "blocked_urls": blocked_urls
        },
        "results": processed_results
    }
