import json
import logging

from datetime import datetime, timezone


logger = logging.getLogger("security_audit")

logger.setLevel(logging.INFO)


def audit_event(
    event: str,
    query_id: str,
    user_id: str,
    **details,
):

    record = {
        "event": event,
        "query_id": query_id,
        "user_id": user_id,
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),
        **details,
    }

    logger.info(
        json.dumps(record, ensure_ascii=False)
    )
