"""Tell the family: an Amazon SNS message (email/SMS subscribers) plus an alert row the dashboard shows."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from . import config, store

REASONS = {
    "no_answer": "did not answer the check-in call",
    "concern": "may need a look",
    "urgent": "may need help right now",
}


def alert_family(elder: dict, checkin: dict, reason: str, detail: str = "") -> dict:
    name = elder.get("name", "Your family member")
    headline = f"{name} {REASONS.get(reason, reason)}"
    body_lines = [headline + "."]
    if detail:
        body_lines.append(detail)
    if checkin.get("transcript"):
        body_lines.append(f'They said: "{checkin["transcript"]}"')
    body_lines.append(f"Check-in {checkin['id']} at {checkin['created_at']} UTC.")
    alert = {
        "id": uuid.uuid4().hex[:12],
        "elder_id": elder["id"],
        "checkin_id": checkin["id"],
        "reason": reason,
        "headline": headline,
        "message": "\n".join(body_lines),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "delivered": False,
    }
    s = config.settings
    if not s.is_mock and s.alert_topic_arn:
        import boto3
        boto3.client("sns", region_name=s.region).publish(
            TopicArn=s.alert_topic_arn, Subject=f"Saathi: {headline}"[:99], Message=alert["message"])
        alert["delivered"] = True
    else:
        print(f"[family alert] {alert['message']}")
    store.repo().put_alert(alert)
    return alert
