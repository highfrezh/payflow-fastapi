import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.notifications.models import OutboxEvent


class OutboxRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    def add(self, event: OutboxEvent) -> None:
        """Queue an outbox event. Caller commits or rolls back."""
        self.session.add(event)

    async def fetch_pending(self, limit: int = 100) -> list[OutboxEvent]:
        """Unprocessed events, oldest first. Used by the worker."""
        stmt = (
            select(OutboxEvent)
            .where(OutboxEvent.processed_at.is_(None))
            .order_by(OutboxEvent.created_at)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def mark_processed(self, event_id: uuid.UUID) -> None:
        """Mark an event as delivered. Caller commits."""
        event = await self.session.get(OutboxEvent, event_id)
        if event:
            event.processed_at = datetime.now(timezone.utc)