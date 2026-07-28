from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from app.models import ScheduledTask
from typing import List, Optional
import uuid
import logging
from datetime import datetime

logger = logging.getLogger("ami.scheduler")

async def create_scheduled_task(
    db: AsyncSession,
    description: str,
    prompt: str,
    cron_expression: Optional[str] = None,
    interval_seconds: Optional[int] = None
) -> ScheduledTask:
    task = ScheduledTask(
        description=description,
        prompt=prompt,
        cron_expression=cron_expression,
        interval_seconds=interval_seconds
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task

async def list_scheduled_tasks(db: AsyncSession) -> List[ScheduledTask]:
    stmt = select(ScheduledTask).order_by(desc(ScheduledTask.created_at))
    result = await db.execute(stmt)
    return list(result.scalars().all())

async def delete_scheduled_task(db: AsyncSession, task_id: uuid.UUID) -> Optional[ScheduledTask]:
    stmt = select(ScheduledTask).where(ScheduledTask.id == task_id)
    result = await db.execute(stmt)
    task = result.scalars().first()
    if task:
        await db.delete(task)
        await db.commit()
    return task
