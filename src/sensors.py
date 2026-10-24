#########################################################
# File: sensor.py
# Author: Job Sava
# Date: 10/19/2026
#
# Description: Generate sensor and sensor data class
#########################################################

import random

## class Sensor: creates a sensor object and means to generate reading for that object
class Sensor: 
    def __init__(self, meas_type, min_value, max_value):
        self.meas_type = meas_type
        self.min_value = min_value
        self.max_value = max_value

    # Generate sensor reading between min and max threshold
    def generate_reading(self):
        value = random.uniform(self.min_value, self.max_value)
        return round(value, 2)

    # Genereate bad sensor reading by adding a random value between 100-400 to the min and max threshold. (Still a chance for valid reading)
    def generate_bad_reading(self):
        value = random.uniform(self.min_value + random.randint(100, 400), self.max_value + random.randint(100,400))
        return round(value, 2)

## class: SensorData: creates a dictionary of different sensor data types (temperature, humidity, pressure)
#                     that are within realistic ranges and returns a dictionary of sensor readings.
class SensorData:
    def __init__(self):
        self.sensors = {
            "temperature_c": Sensor("temperature", -50, 85),
            "humidity_percent": Sensor("humidity", 0, 100),
            "pressure_hpa": Sensor("pressure", 950, 1050),
        }

    # Generate a dictionary of sensor readings
    def generate_readings(self):
        readings = {}

        for sens_type, sensor in self.sensors.items():
            if(random.random() < 0.05):
                readings[sens_type] = sensor.generate_bad_reading()
            else:
                readings[sens_type] = sensor.generate_reading()

        return readings
    