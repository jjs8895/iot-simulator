#########################################################
# File: simulator.py
# Author: Job Sava
# Date: 10/19/2026
#
# Description: Simulation execution
#########################################################

from device import Device
from payload import Payload
from client import Client

from pathlib import Path
import json
import time
import random
import argparse

###################################
# function: get_configs()
# task: read IaaS and FaaS endpoints from config.json
# return: an dictionary of both endpoints
###################################
def get_endpoints():
    with open("config.json", "r") as file:
        endpoints = json.load(file)
    return endpoints

def get_cmd_configs():
    parser = argparse.ArgumentParser(description="IoT Simulation Configurations")

    parser.add_argument("-d", "--deployment", type=str, choices=["IaaS", "FaaS"], help="Deployment model (IaaS or FaaS)")
    parser.add_argument("-dc", "--device_count", type=int, help="Number of IoT devices to simulate")
    parser.add_argument("-tp", "--traffic_pattern", type=str, choices=["steady", "burst", "idle"], help="IoT traffic pattern")
    parser.add_argument("-dur", "--simulation_duration_seconds", type=int, help="Total simulation duration in seconds")
    parser.add_argument("-bi", "--burst_interval_seconds", type=int, help="Interval between burst events in seconds")
    parser.add_argument("-bd", "--burst_duration_seconds", type=int, help="Duration of each burst in seconds")
    parser.add_argument("-i", "--idle_duration_seconds", type=int, help="Duration of idle periods in seconds")

    return parser.parse_args()

def transmit_batch(client, payload):
    data = payload.format_payload()
    response = client.send_payload(data)
    print(f"Batch {payload.batch_id} sent. "f"HTTP status: {response.status_code}")

######################################################################
# function: start_simulation_steady(device_count, sim_duration)
# task: runs the steady workload IoT simulation. The number of devices and length of simulation are configurable.
#       number of sensor data generated per simulation is not set
# return: null 
######################################################################
def start_simulation_steady(device_count, sim_duration, client):
    batch_number = 1
    
    devices = [Device(f"sim-device-{i + 1:03d}") for i in range(device_count)]
    payload = Payload(batch_id=f"sim-batch-{batch_number:06d}", source="iot-simulator")

    records = []

    start_time = time.perf_counter()
    while(time.perf_counter() - start_time < sim_duration):
        for device in devices:
            record = device.generate_record()
            payload.add_record(record)
            records.append(record)
        transmit_batch(client, payload)
        batch_number += 1
        payload = Payload(batch_id=f"sim-batch-{batch_number:06d}", source="iot-simulator")
        time.sleep(random.uniform(0.1, 2))

    save_output(records, "output_steady.json")

######################################################################
# function: start_simulation_burst(device_count, sim_duration, burst_interval, burst_duration)
# task: runs the burst workload IoT simulation. The number of devices, length of simulation, burst interval, 
#       and burst duration are configurable. Number of sensor data generated per simulation is not set
# return: null 
######################################################################
def start_simulation_burst(device_count, sim_duration, burst_interval, burst_duration, client):
    batch_number = 1
    
    devices = [Device(f"sim-device-{i + 1:03d}") for i in range(device_count)]
    payload = Payload(batch_id=f"sim-batch-{batch_number:06d}", source="iot-simulator")

    records = []

    start_time = time.perf_counter()
    while(time.perf_counter() - start_time < sim_duration):
        burst_start_time = time.perf_counter()
        while((time.perf_counter() - burst_start_time) < burst_duration):
            for device in devices:
                record = device.generate_record()
                payload.add_record(record)
                records.append(record)
            transmit_batch(client, payload)
            batch_number += 1
            payload = Payload(batch_id=f"sim-batch-{batch_number:06d}", source="iot-simulator")
            time.sleep(random.uniform(0.1, 2))
        next_burst_time = burst_start_time + burst_interval
        remaining_time = next_burst_time - time.perf_counter()
        if(remaining_time > 0):
            time.sleep(remaining_time)
    
    save_output(records, "output_burst.json")

######################################################################
# function: start_simulation_idle(device_count, sim_duration, idle_duration)
# task: runs the burst workload IoT simulation. The number of devices, length of simulation, and idle duration
#       are configurable. Number of sensor data generated per simulation is not set
# return: null 
######################################################################
def start_simulation_idle(device_count, sim_duration, idle_duration, client):
    batch_number = 1

    devices = [Device(f"sim-device-{i + 1:03d}") for i in range(device_count)]
    payload = Payload(batch_id=f"sim-batch-{batch_number:06d}", source="iot-simulator")

    records = []

    start_time = time.perf_counter()
    idle_start_time = random.uniform(0, sim_duration - idle_duration)
    end_idle = idle_start_time + idle_duration
    while(time.perf_counter() - start_time < sim_duration):
        if((time.perf_counter() - start_time) < idle_start_time or (time.perf_counter() - start_time) >= end_idle):
            for device in devices:
                record = device.generate_record()
                payload.add_record(record)
                records.append(record)
            transmit_batch(client, payload)
            batch_number += 1
            payload = Payload(batch_id=f"sim-batch-{batch_number:06d}", source="iot-simulator")
            time.sleep(random.uniform(0.1, 2))
        else:
            remaining_idle = end_idle - (time.perf_counter() - start_time)
            time.sleep(remaining_idle)

    save_output(records, "output_burst.json")

def save_output(records, filename):
    archive = Payload(batch_id="sim-local-archive", source="iot-simulator")

    for record in records:
        archive.add_record(record)

    output = archive.format_payload()
    output_path = ( Path(__file__).resolve().parent.parent / "data" / filename)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(output, file, indent=4)


def main():

    endpoint = get_endpoints()

    configs = get_cmd_configs()
    device_count = configs.device_count
    sim_duration = configs.simulation_duration_seconds
    deployment = configs.deployment or endpoint.get("deployment", "IaaS")
    endpoint = endpoint["endpoints"][deployment]
    client = Client(endpoint)
    traffic_pattern = configs.traffic_pattern
    burst_interval = configs.burst_interval_seconds
    burst_duration = configs.burst_duration_seconds
    idle_duration = configs.idle_duration_seconds

    if(traffic_pattern == "steady"):
        start_simulation_steady(device_count, sim_duration, client)
    elif(traffic_pattern == "burst"):
        start_simulation_burst(device_count, sim_duration, burst_interval, burst_duration, client)
    elif(traffic_pattern == "idle"):
        start_simulation_idle(device_count, sim_duration, idle_duration, client)
main()