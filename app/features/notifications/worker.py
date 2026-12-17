"""
Background worker that processes outbox_events.

Run in a separate terminal from uvicorn:
    python -m app.features.notifications.worker
"""
import asyncio
import logging

from app.core.database import AsyncSessionLocal
from app.features.notifications.repository import OutboxRepository

logger = logging.getLogger("payflow.worker")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)

POLL_INTERVAL_SECONDS = 2


async def handle_event(event) -> None:
    """Process one outbox event. For now: pretend to send an email."""
    if event.event_type == "transfer.completed":
        payload = event.payload
        logger.info(
            "📧 [FAKE EMAIL] Transfer receipt "
            "-> source=%s  destination=%s  amount=%s UAD  txn=%s",
            payload["source_account_number"],
            payload["destination_account_number"],
            payload["amount"],
            payload["transaction_id"],
        )
    else:
        logger.warning("Unknown event_type=%s — skipping", event.event_type)


async def process_batch() -> int:
    """Fetch pending events, handle each, mark processed, commit. Returns count."""
    async with AsyncSessionLocal() as session:
        repo = OutboxRepository(session)
        events = await repo.fetch_pending(limit=100)

        for event in events:
            try:
                await handle_event(event)
            except Exception:
                # In a real system: retry with backoff, move to dead-letter queue.
                # For now: log and skip so one bad event doesn't block the queue.
                logger.exception("Failed to handle event %s", event.id)
                continue

            await repo.mark_processed(event.id)

        await session.commit()
        return len(events)


async def run_forever() -> None:
    logger.info("Worker started. Polling every %ss...", POLL_INTERVAL_SECONDS)
    while True:
        try:
            count = await process_batch()
            if count:
                logger.info("Processed %d outbox event(s)", count)
        except Exception:
            logger.exception("Worker loop error (will keep polling)")
        await asyncio.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    asyncio.run(run_forever())