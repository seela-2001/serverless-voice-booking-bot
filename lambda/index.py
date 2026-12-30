import os
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import ClientError

TABLE_NAME = os.environ["TABLE_NAME"]
INDEX_NAME = "AppointmentsSecondIndex"
TZ = ZoneInfo("Africa/Cairo")
OPEN_TIME, CLOSE_TIME = "09:00", "17:00"

table = boto3.resource("dynamodb").Table(TABLE_NAME)


def slot(intent, name):
    value = (intent.get("slots") or {}).get(name)
    return value["value"].get("interpretedValue") if value else None


def close(intent, message, state="Fulfilled"):
    return {
        "sessionState": {"dialogAction": {"type": "ElicitIntent"}},
        "messages": [{
            "contentType": "PlainText",
            "content": f"{message} Can I help you with anything else?",
        }],
    }

def retry(intent, slot_name, message):
    intent["slots"][slot_name] = None
    intent["state"] = "InProgress"
    intent["confirmationState"] = "None"
    return {
        "sessionState": {
            "dialogAction": {"type": "ElicitSlot", "slotToElicit": slot_name},
            "intent": intent,
        },
        "messages": [{"contentType": "PlainText", "content": message}],
    }


def upcoming(phone):
    now = datetime.now(TZ)
    today, current = now.strftime("%Y-%m-%d"), now.strftime("%H:%M")
    items = table.query(
        IndexName=INDEX_NAME,
        KeyConditionExpression=Key("phone").eq(phone) & Key("date").gte(today),
    )["Items"]
    items = [i for i in items if (i["date"], i["time"]) > (today, current)]
    return sorted(items, key=lambda i: (i["date"], i["time"]))


def find_problem(intent):
    date, time = slot(intent, "Date"), slot(intent, "Time")
    now = datetime.now(TZ)
    if date:
        day = datetime.strptime(date, "%Y-%m-%d").date()
        if not now.date() <= day <= now.date() + timedelta(days=60):
            intent["slots"]["Time"] = None
            return "Date", "Please choose a day within the next 60 days. What day would you like?"
    if time:
        if not OPEN_TIME <= time < CLOSE_TIME or time[-2:] not in ("00", "30"):
            return "Time", "We book every half hour, from 9 AM to 5 PM. What time would you like?"
        if date == now.strftime("%Y-%m-%d") and time <= now.strftime("%H:%M"):
            return "Time", "That time is in the past. What time would you like?"
    
    if date and time:
        taken = table.query(
            KeyConditionExpression=Key("date").eq(date) & Key("time").eq(time)
        )["Items"]
        if taken:
            return "Time", "That time is already taken. What other time would you like?"
        
    return None


def book(intent, phone):
    date, time, name = (slot(intent, s) for s in ("Date", "Time", "Name"))
    if not (date and time and name):
        return close(intent, "I missed some details. Please try again.", "Failed")

    try:
        when = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
    except ValueError:
        return close(intent, "I could not understand the date or time.", "Failed")

    if when <= datetime.now(TZ):
        if when.date() < datetime.now(TZ).date():
            intent["slots"]["Time"] = None
            return retry(intent, "Date", "That date is in the past. What day would you like?")
        return retry(intent, "Time", "That time is in the past. What time would you like?")
    if not OPEN_TIME <= time < CLOSE_TIME or when.minute not in (0, 30):
        return retry(intent, "Time", "We book every half hour, from 9 AM to 5 PM. What time would you like?")

    try:
        table.put_item(
            Item={"date": date, "time": time, "phone": phone, "name": name},
            ConditionExpression="attribute_not_exists(#d)",
            ExpressionAttributeNames={"#d": "date"},
        )
    except ClientError as e:
        if e.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        return retry(intent, "Time", "That time is already taken. What other time would you like?")
    
    return close(intent, f"Booked on {date} at {time}.")


def check(intent, phone):
    items = upcoming(phone)
    if not items:
        return close(intent, "You have no upcoming appointments.")
    listed = ", ".join(f"{i['date']} at {i['time']}" for i in items)
    return close(intent, f"Your appointments: {listed}.")


def cancel(intent, phone):
    date = slot(intent, "Date")
    matches = [i for i in upcoming(phone) if i["date"] == date]
    if not matches:
        return close(intent, "I found no appointment on that date.", "Failed")
    item = matches[0]
    table.delete_item(Key={"date": item["date"], "time": item["time"]})
    return close(intent, f"Cancelled your appointment on {date} at {item['time']}.")


HANDLERS = {
    "BookAppointment": book,
    "CheckAppointment": check,
    "CancelAppointment": cancel,
}


def lambda_handler(event, context):
    intent = event["sessionState"]["intent"]
    if event.get("invocationSource") == "DialogCodeHook":
        problem = find_problem(intent)
        if problem:
            return retry(intent, *problem)
        return {"sessionState": {"dialogAction": {"type": "Delegate"}, "intent": intent}}
    
    phone = re.sub(r"[^\d+]", "", slot(intent, "Phone") or "")
    handler = HANDLERS.get(intent["name"])

    if not handler or not phone:
        return close(intent, "Sorry, I could not process that.", "Failed")
    return handler(intent, phone)
