#########################################################
# File: interpreter.py
# Author: Kyle Colsten
# Date: 10/26/2026
#
# Description: Validates simulator payloads and inserts them into MySQL
#########################################################
import argparse
import getpass
import json
import math
import os
import sys
from datetime import datetime, timezone

# Valid range for each reading. These match the limits in sensors.py,
# so anything outside them is a bad reading.
VALID_RANGES = {
    "temperature_c": (-50, 85),
    "humidity_percent": (0, 100),
    "pressure_hpa": (950, 1050),
}

INSERT_SQL = (
    "INSERT INTO sensor_readings "
    "(message_id, device_id, sequence_number, recorded_at, temperature_c, humidity_percent, pressure_hpa, "
    "simulation_type, burst_duration, burst_interval, idle_duration, deployment) "
    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
)

SIMULATION_TYPES = ("steady", "burst", "idle")

DEPLOYMENTS = ("IaaS", "FaaS")

# Values the simulator sends for a setting that doesn't apply to the run (e.g. idle_duration in a burst run)
NOT_APPLICABLE = ("", "n/a", "none", "null")


###################################
# function: get_deployment()
# task: work out which deployment this code is running in. Uses the DEPLOYMENT environment variable
#       (IaaS or FaaS) if it is set. Otherwise it is FaaS when K_SERVICE is set, which Cloud Run does
#       automatically for every function
# return: "IaaS", "FaaS", or None if it can't tell; raises ValueError if DEPLOYMENT isn't one of those
###################################
def get_deployment():
    value = os.environ.get("DEPLOYMENT", "").strip()
    if value:
        for deployment in DEPLOYMENTS:
            if value.lower() == deployment.lower():
                return deployment
        raise ValueError(f"DEPLOYMENT={value!r} is not one of {', '.join(DEPLOYMENTS)}")
    if os.environ.get("K_SERVICE"):
        return "FaaS"
    return None


###################################
# function: parse_duration(name, value)
# task: turn a simulation setting in seconds ("15", 15, or "N/A") into an int for MySQL
# return: an int number of seconds, or None when the setting doesn't apply; raises ValueError if invalid
###################################
def parse_duration(name, value):
    if value is None or (isinstance(value, str) and value.strip().lower() in NOT_APPLICABLE):
        return None
    if isinstance(value, bool):
        raise ValueError(f"{name}={value!r} is not a number of seconds")
    try:
        seconds = int(value.strip()) if isinstance(value, str) else int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name}={value!r} is not a number of seconds")
    if isinstance(value, float) and value != seconds:
        raise ValueError(f"{name}={value!r} is not a whole number of seconds")
    if seconds < 0:
        raise ValueError(f"{name}={value!r} is negative")
    return seconds


###################################
# function: parse_simulation_settings(payload)
# task: read the batch-level simulation settings (simulation_type, burst_duration, burst_interval,
#       idle_duration) that apply to every record in the payload. Missing settings are stored as NULL,
#       so older payloads and hand-made test records still insert
# return: a tuple of the four settings columns of INSERT_SQL, in order; raises ValueError if invalid
###################################
def parse_simulation_settings(payload):
    if not isinstance(payload, dict):
        return (None, None, None, None)

    simulation_type = payload.get("simulation_type")
    if simulation_type is not None:
        if not isinstance(simulation_type, str) or simulation_type.strip().lower() not in SIMULATION_TYPES:
            raise ValueError(f"simulation_type={simulation_type!r} is not one of {', '.join(SIMULATION_TYPES)}")
        simulation_type = simulation_type.strip().lower()

    return (
        simulation_type,
        parse_duration("burst_duration", payload.get("burst_duration")),
        parse_duration("burst_interval", payload.get("burst_interval")),
        parse_duration("idle_duration", payload.get("idle_duration")),
    )


###################################
# task: converts an ISO 8601 timestamp (2026-10-24T15:28:42.158246Z) into a form MySQL accepts
# return: a datetime in UTC with no timezone attached
###################################
def parse_timestamp(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


###################################
# function: validate_record(record)
# task: check that a record has every field and that every reading is within VALID_RANGES
# return: a tuple of the record's columns of INSERT_SQL, in order, or raises ValueError with the reason
###################################
def validate_record(record):
    if not isinstance(record, dict):
        raise ValueError("record is not a JSON object")

    for field in ("message_id", "device_id"):
        value = record.get(field)
        if not isinstance(value, str) or not value or len(value) > 64:
            raise ValueError(f"{field} missing or invalid")

    sequence_number = record.get("sequence_number")
    if isinstance(sequence_number, bool) or not isinstance(sequence_number, int) or sequence_number < 1:
        raise ValueError("sequence_number missing or invalid")

    try:
        recorded_at = parse_timestamp(record["timestamp"])
    except (KeyError, TypeError, AttributeError, ValueError):
        raise ValueError("timestamp missing or invalid")

    readings = record.get("readings")
    if not isinstance(readings, dict):
        raise ValueError("readings missing")

    values = []
    for name, (low, high) in VALID_RANGES.items():
        value = readings.get(name)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{name} missing or not a number")
        if not low <= value <= high:
            raise ValueError(f"{name}={value} outside {low} to {high}")
        values.append(value)

    return (record["message_id"], record["device_id"], sequence_number, recorded_at, *values)


###################################
# function: parse_message(messageJson)
# task: parse a simulator payload ({"records": [...]}), a list of records, or a single record,
#       and split the records into valid and rejected. The payload's simulation settings are
#       added to every valid row. Invalid settings reject the whole payload (ValueError)
# return: (rows ready for insert_rows, list of (message_id, reason) for rejected records)
###################################
def parse_message(messageJson):
    if isinstance(messageJson, (str, bytes)):
        payload = json.loads(messageJson)
    else:
        payload = messageJson

    if isinstance(payload, dict) and "records" in payload:
        records = payload["records"]
        settings = parse_simulation_settings(payload)
    elif isinstance(payload, list):
        records = payload
        settings = (None, None, None, None)
    else:
        records = [payload]
        settings = (None, None, None, None)

    if not isinstance(records, list):
        raise ValueError("records is not a list")

    rows = []
    rejected = []
    for index, record in enumerate(records):
        try:
            rows.append(validate_record(record) + settings)
        except ValueError as error:
            message_id = record.get("message_id") if isinstance(record, dict) else None
            rejected.append((message_id or f"record #{index}", str(error)))

    return rows, rejected


###################################
# function: connect(password)
# task: open a MySQL connection. Settings come from the DB_HOST, DB_PORT, DB_USER,
#       DB_PASSWORD and DB_NAME environment variables; password overrides DB_PASSWORD
# return: a pymysql connection
###################################
def connect(password=None):
    import pymysql  # imported here so --dry-run works without it installed

    user = os.environ.get("DB_USER")
    if not user:
        raise RuntimeError("Set DB_USER (and DB_HOST if the database is on another VM) before inserting")

    return pymysql.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        port=int(os.environ.get("DB_PORT", "3306")),
        user=user,
        password=password or os.environ.get("DB_PASSWORD", ""),
        database=os.environ.get("DB_NAME", "mydb"),
        connect_timeout=10,
    )


###################################
# function: insert_rows(connection, rows, deployment)
# task: insert validated rows into sensor_readings in one transaction, labelling each row with the
#       deployment that received it (IaaS or FaaS)
# return: number of rows inserted
###################################
def insert_rows(connection, rows, deployment):
    with connection.cursor() as cursor:
        cursor.executemany(INSERT_SQL, [row + (deployment,) for row in rows])
    connection.commit()
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description="Validate simulator output and insert it into MySQL")
    parser.add_argument("input", nargs="?", help="JSON file to read (reads stdin if omitted)")
    parser.add_argument("--dry-run", action="store_true", help="validate only, don't touch the database")
    args = parser.parse_args()

    if args.input:
        with open(args.input, "r", encoding="utf-8") as file:
            text = file.read()
    else:
        text = sys.stdin.read()

    rows, rejected = parse_message(text)

    for message_id, reason in rejected:
        print(f"REJECTED {message_id}: {reason}", file=sys.stderr)
    print(f"{len(rows)} valid, {len(rejected)} rejected")

    if args.dry_run or not rows:
        return

    user = os.environ.get("DB_USER")
    if not user:
        raise SystemExit("Set DB_USER (and DB_HOST if the database is on another VM) before inserting")
    password = os.environ.get("DB_PASSWORD") or getpass.getpass(f"MySQL password for {user}: ")

    connection = connect(password)
    try:
        inserted = insert_rows(connection, rows, get_deployment())
    finally:
        connection.close()
    print(f"Inserted {inserted} rows into sensor_readings")


if __name__ == "__main__":
    main()
