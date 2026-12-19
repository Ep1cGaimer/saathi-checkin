from saathi.assess import assess_rules

MEDS = [{"name": "Amlodipine"}]


def test_fine_and_took_medicine_hindi():
    r = assess_rules("मैं ठीक हूँ, दवा ले ली", MEDS)
    assert r["level"] == "ok" and r["took_medicine"] == "yes"


def test_dizzy_is_concern():
    assert assess_rules("thoda chakkar aa raha hai", MEDS)["level"] == "concern"


def test_chest_pain_is_urgent_in_devanagari():
    assert assess_rules("सीने में दर्द हो रहा है", MEDS)["level"] == "urgent"


def test_missed_medicine_raises_concern():
    r = assess_rules("I am fine but I forgot the tablet", MEDS)
    assert r["took_medicine"] == "no" and r["level"] == "concern"


def test_silence_is_concern():
    assert assess_rules("  ", MEDS)["level"] == "concern"
