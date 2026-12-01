#########################################################
# File: main.py
# Date: 10/26/2026
#
# Description: Ingest entry point, used by both the Cloud Run function (FaaS)
#              and the ingest VM (IaaS). Receives sensor payloads over HTTP,
#              validates them with interpreter.py, and inserts the valid
#              records into MySQL labelled with the deployment
#########################################################

import threading

import functions_framework

from interpreter import connect, get_deployment, insert_rows, parse_message

# Saved with every row. Refuse to start without it, so a missing setting can't
# quietly fill the table with rows that don't say where they came from.
DEPLOYMENT = get_deployment()
if DEPLOYMENT is None:
    raise RuntimeError("Set DEPLOYMENT=IaaS or DEPLOYMENT=FaaS before starting the ingest server")

# Kept between requests so each request doesn't open a new MySQL connection.
# The lock keeps two requests from using the connection at the same time.
_connection = None
_connection_lock = threading.Lock()


###################################
# function: store_rows(rows)
# task: insert rows using the shared connection, reconnecting if MySQL dropped it
# return: number of rows inserted
###################################
def store_rows(rows):
    global _connection
    with _connection_lock:
        try:
            if _connection is None:
                _connection = connect()
            else:
                _connection.ping(reconnect=True)
            return insert_rows(_connection, rows, DEPLOYMENT)
        except Exception:
            # Throw the connection away so the next request starts fresh
            if _connection is not None:
                try:
                    _connection.close()
                except Exception:
                    pass
            _connection = None
            raise


###################################
# function: ingest(request)
# task: HTTP handler. Accepts a simulator payload ({"records": [...]}), a list of records,
#       or a single record, and inserts the records that pass validation
# return: JSON summary of what was inserted and rejected
###################################
@functions_framework.http
def ingest(request):
    if request.method != "POST":
        return {"error": "POST a JSON payload"}, 405

    try:
        rows, rejected = parse_message(request.get_data(as_text=True))
    except ValueError as error:
        return {"error": f"could not parse body: {error}"}, 400

    # Shows up in the function's logs in Cloud Logging
    for message_id, reason in rejected:
        print(f"REJECTED {message_id}: {reason}")

    if rows:
        store_rows(rows)

    return {
        "deployment": DEPLOYMENT,
        "inserted": len(rows),
        "rejected": [{"message_id": message_id, "reason": reason} for message_id, reason in rejected],
    }, 200
