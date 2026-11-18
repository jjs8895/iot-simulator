#########################################################
# File: payload.py
# Author: Job Sava
# Date: 10/19/2026
#
# Description: Generate records class
#########################################################

from datetime import datetime, timezone

class Record:
    def __init__(self, message_id, device_id, sequence_number, readings):
        self.message_id = message_id
        self.device_id = device_id
        self.sequence_number = sequence_number
        self.timestamp = datetime.now(timezone.utc)
        self.readings = readings

    def format_record(self):
        return {
            "message_id": self.message_id,
            "device_id": self.device_id,
            "sequence_number": self.sequence_number,
            "timestamp": format_timestamp(self.timestamp),
            "readings": self.readings,
        }

class Payload:
    def __init__(self, batch_id, source, sim_type, burst_dur, burst_int, idle_dur):
        self.schema_version = "1.0"
        self.batch_id = batch_id
        self.source = source
        self.generated_at = datetime.now(timezone.utc)
        self.sim_type = sim_type
        self.burst_dur = burst_dur
        self.burst_int = burst_int
        self.idle_dur = idle_dur
        self.records = []

    def add_record(self, record): 
        self.records.append(record) 

    def format_payload(self):
        return {
            "schema_version": self.schema_version,
            "batch_id": self.batch_id,
            "source": self.source,
            "generated_at": format_timestamp(self.generated_at),
            "record_count": len(self.records),
            "simulation_type": self.sim_type,
            "burst_duration": self.burst_dur,
            "burst_interval": self.burst_int,
            "idle_duration": self.idle_dur,
            "records": [
                record.format_record() for record in self.records
            ],
        }

def format_timestamp(timestamp):
    return timestamp.isoformat().replace("+00:00", "Z")
