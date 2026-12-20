from saathi import prescription


def test_rules_read_sample_prescription():
    meds = {m["name"]: m for m in prescription.parse_rules(prescription.SAMPLE_LINES)}
    assert set(meds) == {"Amlodipine", "Metformin", "Atorvastatin", "Vitamin D3"}
    assert meds["Amlodipine"]["times"] == ["morning"]
    assert meds["Amlodipine"]["strength"] == "5 mg"
    assert meds["Amlodipine"]["food"] == "after food"
    assert meds["Amlodipine"]["duration_days"] == 30
    assert meds["Metformin"]["times"] == ["morning", "night"]
    assert meds["Atorvastatin"]["times"] == ["night"]
    assert meds["Vitamin D3"]["weekly_on"] == "Sunday"
    assert meds["Vitamin D3"]["form"] == "capsule"


def test_rules_read_abbreviations():
    meds = prescription.parse_rules(["Tab Pantoprazole 40mg OD before food x 2 weeks", "Syp Benadryl 5 ml TDS"])
    assert meds[0]["times"] == ["morning"] and meds[0]["food"] == "before food" and meds[0]["duration_days"] == 14
    assert meds[1]["times"] == ["morning", "afternoon", "night"] and meds[1]["form"] == "syrup"


def test_due_now_respects_weekday_and_slot():
    schedule = {"medicines": prescription.parse_rules(prescription.SAMPLE_LINES)}
    morning_sunday = [m["name"] for m in prescription.due_now(schedule, "morning", "Sunday")]
    morning_monday = [m["name"] for m in prescription.due_now(schedule, "morning", "Monday")]
    assert "Vitamin D3" in morning_sunday and "Vitamin D3" not in morning_monday
    assert [m["name"] for m in prescription.due_now(schedule, "night", "Monday")] == ["Metformin", "Atorvastatin"]

def test_subscription_error_uses_image_reader(monkeypatch):
    import dataclasses
    from botocore.exceptions import ClientError

    def unavailable(image):
        raise ClientError({"Error": {"Code": "SubscriptionRequiredException"}}, "DetectDocumentText")

    def converse(system, user, **kwargs):
        if "image" in kwargs:
            assert kwargs["image"] == b"fictional photo"
            return "Tab Amlodipine 5mg 1-0-0"
        assert "Amlodipine" in user
        return '{"medicines":[{"name":"Amlodipine","times":["morning"]}]}'

    settings = prescription.config.settings
    monkeypatch.setattr(prescription.config, "settings", dataclasses.replace(settings, mode="aws"))
    monkeypatch.setattr(prescription, "read_text", unavailable)
    monkeypatch.setattr(prescription.llm, "converse", converse)
    schedule = prescription.build_schedule(b"fictional photo", "sample.png")
    assert schedule["reader"] == schedule["source"] == "bedrock"
    assert not schedule["confirmed"]
    assert schedule["medicines"][0]["name"] == "Amlodipine"
