#########################################################
# File: device.py
# Author: Job Sava
# Date: 10/19/2026
#
# Description: Generates devices
#########################################################

from sensors import SensorData
from payload import Record


class Device:
    def __init__(self, device_id):
        self.device_id = device_id
        self.sequence_number = 0
        self.sensor_data = SensorData()

    def generate_record(self):
        self.sequence_number += 1

        readings = self.sensor_data.generate_readings()

        message_id = (f"{self.device_id}-{self.sequence_number:06d}")

        return Record(
            message_id=message_id,
            device_id=self.device_id,
            sequence_number=self.sequence_number,
            readings=readings,
        )