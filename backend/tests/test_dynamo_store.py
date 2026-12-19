"""The DynamoDB store against moto, with the same table shape template.yaml creates."""
import boto3
from moto import mock_aws

from saathi.store import DynamoStore, Repo


@mock_aws
def test_dynamo_repo_roundtrip():
    ddb = boto3.client("dynamodb", region_name="us-east-1")
    attrs = ["PK", "SK", "GSI1PK", "GSI1SK"]
    ddb.create_table(
        TableName="saathi", BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[{"AttributeName": a, "AttributeType": "S"} for a in attrs],
        KeySchema=[{"AttributeName": "PK", "KeyType": "HASH"}, {"AttributeName": "SK", "KeyType": "RANGE"}],
        GlobalSecondaryIndexes=[{"IndexName": "GSI1", "Projection": {"ProjectionType": "ALL"},
                                 "KeySchema": [{"AttributeName": "GSI1PK", "KeyType": "HASH"},
                                               {"AttributeName": "GSI1SK", "KeyType": "RANGE"}]}],
    )
    repo = Repo(DynamoStore("saathi", "us-east-1"))
    repo.put_elder({"id": "e1", "name": "Kamala"})
    repo.put_schedule("e1", {"medicines": [{"name": "Amlodipine", "duration_days": 30}], "confidence": 0.9})
    repo.put_checkin({"id": "c1", "elder_id": "e1", "created_at": "2026-12-19T04:00:00+00:00", "status": "ringing"})
    repo.put_checkin({"id": "c2", "elder_id": "e1", "created_at": "2026-12-20T04:00:00+00:00", "status": "ok"})
    assert repo.list_elders() == [{"id": "e1", "name": "Kamala"}]
    assert repo.get_schedule("e1")["medicines"][0]["duration_days"] == 30
    assert repo.get_schedule("e1")["confidence"] == 0.9
    assert [c["id"] for c in repo.list_checkins("e1")] == ["c2", "c1"]
    assert repo.update_checkin("c1", status="ok")["status"] == "ok"
