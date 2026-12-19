"""Persistence: DynamoDB (single table) in AWS mode, an in-memory dict in mock mode.

Table layout (PK / SK):
  ELDER#<id>   / PROFILE       elder profile            GSI1: ELDERS / ELDER#<id>
  ELDER#<id>   / SCHEDULE      medicine schedule
  CHECKIN#<id> / META          one check-in call        GSI1: ELDER#<id> / CHECKIN#<created_at>
  ALERT#<id>   / META          one alert to family      GSI1: ELDER#<id> / ALERT#<created_at>
"""
from __future__ import annotations

import copy
import json
import threading
from decimal import Decimal
from typing import Any

from . import config


def _to_dynamo(obj: Any) -> Any:
    return json.loads(json.dumps(obj), parse_float=Decimal)


def _from_dynamo(obj: Any) -> Any:
    def default(o):
        if isinstance(o, Decimal):
            return int(o) if o == o.to_integral_value() else float(o)
        raise TypeError
    return json.loads(json.dumps(obj, default=default))


class MemoryStore:
    def __init__(self) -> None:
        self._items: dict[tuple[str, str], dict] = {}
        self._lock = threading.Lock()

    def _put(self, item: dict) -> None:
        with self._lock:
            self._items[(item["PK"], item["SK"])] = copy.deepcopy(item)

    def _get(self, pk: str, sk: str) -> dict | None:
        with self._lock:
            item = self._items.get((pk, sk))
            return copy.deepcopy(item) if item else None

    def _query_gsi(self, gsi_pk: str, prefix: str, limit: int, newest_first: bool) -> list[dict]:
        with self._lock:
            rows = [copy.deepcopy(i) for i in self._items.values()
                    if i.get("GSI1PK") == gsi_pk and i.get("GSI1SK", "").startswith(prefix)]
        rows.sort(key=lambda i: i["GSI1SK"], reverse=newest_first)
        return rows[:limit]


class DynamoStore:
    def __init__(self, table_name: str, region: str) -> None:
        import boto3
        self._table = boto3.resource("dynamodb", region_name=region).Table(table_name)

    def _put(self, item: dict) -> None:
        self._table.put_item(Item=_to_dynamo(item))

    def _get(self, pk: str, sk: str) -> dict | None:
        res = self._table.get_item(Key={"PK": pk, "SK": sk})
        return _from_dynamo(res["Item"]) if "Item" in res else None

    def _query_gsi(self, gsi_pk: str, prefix: str, limit: int, newest_first: bool) -> list[dict]:
        from boto3.dynamodb.conditions import Key
        res = self._table.query(
            IndexName="GSI1",
            KeyConditionExpression=Key("GSI1PK").eq(gsi_pk) & Key("GSI1SK").begins_with(prefix),
            ScanIndexForward=not newest_first,
            Limit=limit,
        )
        return [_from_dynamo(i) for i in res.get("Items", [])]


def _strip(item: dict | None) -> dict | None:
    if item is None:
        return None
    return {k: v for k, v in item.items() if k not in ("PK", "SK", "GSI1PK", "GSI1SK")}


class Repo:
    """Domain-level reads and writes on top of either backend."""

    def __init__(self, backend) -> None:
        self.b = backend

    # elders
    def put_elder(self, elder: dict) -> None:
        self.b._put({"PK": f"ELDER#{elder['id']}", "SK": "PROFILE",
                     "GSI1PK": "ELDERS", "GSI1SK": f"ELDER#{elder['id']}", **elder})

    def get_elder(self, elder_id: str) -> dict | None:
        return _strip(self.b._get(f"ELDER#{elder_id}", "PROFILE"))

    def list_elders(self) -> list[dict]:
        return [_strip(i) for i in self.b._query_gsi("ELDERS", "ELDER#", 100, False)]

    # schedule
    def put_schedule(self, elder_id: str, schedule: dict) -> None:
        self.b._put({"PK": f"ELDER#{elder_id}", "SK": "SCHEDULE", **schedule})

    def get_schedule(self, elder_id: str) -> dict | None:
        return _strip(self.b._get(f"ELDER#{elder_id}", "SCHEDULE"))

    # check-ins
    def put_checkin(self, checkin: dict) -> None:
        self.b._put({"PK": f"CHECKIN#{checkin['id']}", "SK": "META",
                     "GSI1PK": f"ELDER#{checkin['elder_id']}",
                     "GSI1SK": f"CHECKIN#{checkin['created_at']}", **checkin})

    def get_checkin(self, checkin_id: str) -> dict | None:
        return _strip(self.b._get(f"CHECKIN#{checkin_id}", "META"))

    def update_checkin(self, checkin_id: str, **fields) -> dict:
        current = self.get_checkin(checkin_id)
        if current is None:
            raise KeyError(checkin_id)
        current.update(fields)
        self.put_checkin(current)
        return current

    def list_checkins(self, elder_id: str, limit: int = 20) -> list[dict]:
        return [_strip(i) for i in self.b._query_gsi(f"ELDER#{elder_id}", "CHECKIN#", limit, True)]

    # alerts
    def put_alert(self, alert: dict) -> None:
        self.b._put({"PK": f"ALERT#{alert['id']}", "SK": "META",
                     "GSI1PK": f"ELDER#{alert['elder_id']}",
                     "GSI1SK": f"ALERT#{alert['created_at']}", **alert})

    def list_alerts(self, elder_id: str, limit: int = 20) -> list[dict]:
        return [_strip(i) for i in self.b._query_gsi(f"ELDER#{elder_id}", "ALERT#", limit, True)]


_repo: Repo | None = None


def repo() -> Repo:
    global _repo
    if _repo is None:
        s = config.settings
        _repo = Repo(MemoryStore() if s.is_mock else DynamoStore(s.table_name, s.region))
    return _repo


def set_repo(r: Repo | None) -> None:
    global _repo
    _repo = r
