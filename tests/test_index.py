import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from botocore.exceptions import ClientError

os.environ.setdefault("TABLE_NAME", "Appointments")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lambda"))

import tests.test_index as test_index  # noqa: E402

TOMORROW = (datetime.now(test_index.TZ) + timedelta(days=1)).strftime("%Y-%m-%d")
YESTERDAY = (datetime.now(test_index.TZ) - timedelta(days=1)).strftime("%Y-%m-%d")


@pytest.fixture(autouse=True)
def table(monkeypatch):
    fake = MagicMock()
    fake.query.return_value = {"Items": []}
    monkeypatch.setattr(test_index, "table", fake)
    return fake


def event(intent, source="FulfillmentCodeHook", **slots):
    values = {k: {"value": {"interpretedValue": v}} for k, v in slots.items()}
    return {"invocationSource": source,
            "sessionState": {"intent": {"name": intent, "slots": values}}}


def booking(source="FulfillmentCodeHook", date=TOMORROW, time="10:00"):
    return event("BookAppointment", source, Name="Test",
                 Phone="01000000000", Date=date, Time=time)


def action(result):
    return result["sessionState"]["dialogAction"]


def text(result):
    return result["messages"][0]["content"]


def test_valid_slot_is_delegated():
    result = test_index.lambda_handler(booking("DialogCodeHook"), None)
    assert action(result)["type"] == "Delegate"


@pytest.mark.parametrize("time", ["08:30", "17:00", "19:00", "10:15"])
def test_bad_time_is_asked_again(time):
    result = test_index.lambda_handler(booking("DialogCodeHook", time=time), None)
    assert action(result)["slotToElicit"] == "Time"


def test_past_date_is_asked_again():
    result = test_index.lambda_handler(booking("DialogCodeHook", date=YESTERDAY), None)
    assert action(result)["slotToElicit"] == "Date"


def test_taken_slot_is_rejected_before_confirmation(table):
    table.query.return_value = {"Items": [{"date": TOMORROW, "time": "10:00"}]}
    result = test_index.lambda_handler(booking("DialogCodeHook"), None)
    assert action(result)["slotToElicit"] == "Time"


def test_booking_saves_item(table):
    result = test_index.lambda_handler(booking(), None)
    table.put_item.assert_called_once()
    assert "Booked on" in text(result)


def test_double_booking_asks_for_another_time(table):
    table.put_item.side_effect = ClientError(
        {"Error": {"Code": "ConditionalCheckFailedException"}}, "PutItem")
    result = test_index.lambda_handler(booking(), None)
    assert action(result)["slotToElicit"] == "Time"


def test_check_without_appointments():
    result = test_index.lambda_handler(
        event("CheckAppointment", Phone="01000000000"), None)
    assert "no upcoming" in text(result)


def test_cancel_deletes_item(table):
    table.query.return_value = {"Items": [{"date": TOMORROW, "time": "10:00"}]}
    result = test_index.lambda_handler(
        event("CancelAppointment", Phone="01000000000", Date=TOMORROW), None)
    table.delete_item.assert_called_once_with(
        Key={"date": TOMORROW, "time": "10:00"})
    assert "Cancelled" in text(result)
