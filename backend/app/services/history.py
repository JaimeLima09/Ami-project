from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from app.models import Session, Message
from typing import List, Optional, Dict, Any
import uuid

async def create_chat_session(db: AsyncSession, title: Optional[str] = None, project_id: Optional[uuid.UUID] = None) -> Session:
    """
    Crea una nueva sesión de conversación.
    """
    if not title:
        title = "Nueva conversación"
    new_session = Session(title=title, project_id=project_id)
    db.add(new_session)
    await db.commit()
    await db.refresh(new_session)
    return new_session

async def get_chat_session(db: AsyncSession, session_id: uuid.UUID) -> Optional[Session]:
    """
    Recupera una sesión de conversación por ID.
    """
    stmt = select(Session).where(Session.id == session_id)
    result = await db.execute(stmt)
    return result.scalars().first()

async def list_chat_sessions(db: AsyncSession) -> List[Session]:
    """
    Lista todas las sesiones de conversación, ordenadas de la más reciente a la más antigua.
    """
    stmt = select(Session).order_by(desc(Session.created_at))
    result = await db.execute(stmt)
    return list(result.scalars().all())

async def get_session_messages(db: AsyncSession, session_id: uuid.UUID) -> List[Message]:
    """
    Obtiene todos los mensajes de una sesión de conversación en orden cronológico.
    """
    stmt = select(Message).where(Message.session_id == session_id).order_by(Message.created_at)
    result = await db.execute(stmt)
    return list(result.scalars().all())

async def save_message(
    db: AsyncSession,
    session_id: uuid.UUID,
    sender: str,
    content: str,
    sources_used: Optional[Dict[str, Any]] = None,
    images: Optional[List[str]] = None
) -> Message:
    """
    Guarda un nuevo mensaje en la base de datos.
    """
    new_message = Message(
        session_id=session_id,
        sender=sender, # 'user' o 'ami'
        content=content,
        sources_used=sources_used,
        images={"items": images} if images else None
    )
    db.add(new_message)
    await db.commit()
    await db.refresh(new_message)
    
    # Opcional: Actualizar el título de la sesión si es el primer mensaje
    # ...
    
    return new_message

async def get_formatted_history(db: AsyncSession, session_id: uuid.UUID, limit: int = 15) -> List[Dict[str, str]]:
    """
    Recupera los últimos mensajes de una sesión y los formatea para ser pasados al LLM
    con el formato compatible con la API de ChatCompletion de OpenAI: {"role": "...", "content": "..."}.
    """
    # Obtenemos los mensajes ordenados por fecha
    stmt = select(Message).where(Message.session_id == session_id).order_by(Message.created_at)
    result = await db.execute(stmt)
    messages = result.scalars().all()
    
    formatted = []
    for msg in messages[-limit:]: # Tomamos los últimos N mensajes para no desbordar el contexto
        role = "user" if msg.sender == "user" else "assistant"
        formatted.append({
            "role": role,
            "content": msg.content
        })
        
    return formatted

async def get_last_message(db: AsyncSession, session_id: uuid.UUID) -> Optional[Message]:
    stmt = select(Message).where(Message.session_id == session_id).order_by(desc(Message.created_at))
    result = await db.execute(stmt)
    return result.scalars().first()

async def get_message_backups(db: AsyncSession, message_id: int):
    # This requires importing FileBackup
    from app.models import FileBackup
    stmt = select(FileBackup).where(FileBackup.message_id == message_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())

async def delete_message(db: AsyncSession, message_id: int):
    stmt = select(Message).where(Message.id == message_id)
    result = await db.execute(stmt)
    msg = result.scalars().first()
    if msg:
        await db.delete(msg)
        await db.commit()

async def create_file_backup(db: AsyncSession, message_id: int, path: str, original_content: Optional[str]):
    from app.models import FileBackup
    backup = FileBackup(message_id=message_id, path=path, original_content=original_content)
    db.add(backup)
    await db.commit()

async def delete_chat_session(db: AsyncSession, session_id: uuid.UUID) -> Optional[Session]:
    """
    Elimina una sesión de chat y todos sus mensajes asociados.
    """
    stmt = select(Session).where(Session.id == session_id)
    result = await db.execute(stmt)
    session = result.scalars().first()
    if session:
        msg_stmt = select(Message).where(Message.session_id == session_id)
        msg_res = await db.execute(msg_stmt)
        for m in msg_res.scalars().all():
            await db.delete(m)
        await db.delete(session)
        await db.commit()
    return session
