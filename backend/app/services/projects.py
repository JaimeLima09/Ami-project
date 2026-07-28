from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from app.models import Project
from typing import List, Optional
import uuid

async def create_project(db: AsyncSession, name: str, path: str) -> Project:
    """
    Crea un nuevo proyecto/entorno de trabajo.
    """
    new_project = Project(name=name, path=path)
    db.add(new_project)
    await db.commit()
    await db.refresh(new_project)
    return new_project

async def list_projects(db: AsyncSession) -> List[Project]:
    """
    Obtiene la lista de todos los proyectos ordenados por fecha de creación.
    """
    stmt = select(Project).order_by(desc(Project.created_at))
    result = await db.execute(stmt)
    return list(result.scalars().all())

async def get_project(db: AsyncSession, project_id: uuid.UUID) -> Optional[Project]:
    """
    Obtiene un proyecto por ID.
    """
    stmt = select(Project).where(Project.id == project_id)
    result = await db.execute(stmt)
    return result.scalars().first()

async def delete_project(db: AsyncSession, project_id: uuid.UUID) -> Optional[Project]:
    """
    Elimina un proyecto y todas sus sesiones y mensajes asociados.
    """
    stmt = select(Project).where(Project.id == project_id)
    result = await db.execute(stmt)
    project = result.scalars().first()
    if project:
        from app.models import Session, Message
        sess_stmt = select(Session).where(Session.project_id == project_id)
        sess_res = await db.execute(sess_stmt)
        sessions = sess_res.scalars().all()
        for s in sessions:
            msg_stmt = select(Message).where(Message.session_id == s.id)
            msg_res = await db.execute(msg_stmt)
            for m in msg_res.scalars().all():
                await db.delete(m)
            await db.delete(s)
        await db.delete(project)
        await db.commit()
    return project
