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

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import time
import random
import argparse
import requests

###################################
# function: get_configs()
# task: read simulation configurations from config.json
# return: an dictionary of configurations
###################################
def get_configs():
    config_path = Path(__file__).resolve().parent.parent / "config.json"
    with config_path.open("r") as file:
        config = json.load(file)
    return config

###################################
# function: get_clients(deployment, config)
# task: create a Client for each deployment target. "both" sends to the IaaS VM and the FaaS function.
#       URLs come from iaas_url and faas_url in config.json
# return: a dictionary of {target name: Client}
###################################
def get_clients(deployment, config):
    targets = ["IaaS", "FaaS"] if deployment == "both" else [deployment]
    return {target: Client(config[f"{target.lower()}_url"]) for target in targets}

###################################
# function: transmit(clients, records, batch_number)
# task: send one round of records to every target at the same time, so a slow target doesn't delay the other.
#       A failed send is printed and the simulation keeps going
# return: null
###################################
def transmit(clients, records, batch_number, sim_type, burst_dur, burst_int, idle_dur):
    batch = Payload(batch_id=f"sim-batch-{batch_number:04d}", source="iot-simulator", sim_type=sim_type, burst_dur=burst_dur, burst_int=burst_int, idle_dur=idle_dur)
    for record in records:
        batch.add_record(record)
    output = batch.format_payload()

    def send(target):
        try:
            clients[target].send_payload(output)
        except requests.RequestException as error:
            print(f"{target} send failed for {output['batch_id']}: {error}")

    with ThreadPoolExecutor(max_workers=len(clients)) as executor:
        executor.map(send, clients)

def get_cmd_configs():
    import argparse

def get_cmd_configs():
    parser = argparse.ArgumentParser(description="IoT Simulation Configurations")

    parser.add_argument("-d", "--deployment", type=str, choices=["IaaS", "FaaS", "both"], help="Deployment model to send to (IaaS, FaaS, or both)")
    parser.add_argument("-dc", "--device_count", type=int, help="Number of IoT devices to simulate")
    parser.add_argument("-tp", "--traffic_pattern", type=str, choices=["steady", "burst", "idle"], help="IoT traffic pattern")
    parser.add_argument("-dur", "--simulation_duration_seconds", type=int, help="Total simulation duration in seconds")
    parser.add_argument("-bi", "--burst_interval_seconds", type=int, help="Interval between burst events in seconds")
    parser.add_argument("-bd", "--burst_duration_seconds", type=int, help="Duration of each burst in seconds")
    parser.add_argument("-i", "--idle_duration_seconds", type=int, help="Duration of idle periods in seconds")

    return parser.parse_args()


######################################################################
# function: start_simulation_steady(device_count, sim_duration)
# task: runs the steady workload IoT simulation. The number of devices and length of simulation are configurable.
#       number of sensor data generated per simulation is not set
# return: null 
######################################################################
def start_simulation_steady(device_count, sim_duration, clients):
    devices = [Device(f"sim-device-{i + 1:03d}") for i in range(device_count)]
    payload = Payload(batch_id="sim-batch-0001", source="iot-simulator", sim_type="steady", burst_dur="N/A", burst_int="N/A", idle_dur="N/A")
    batch_number = 0

    start_time = time.perf_counter()
    while(time.perf_counter() - start_time < sim_duration):
        records = []
        for device in devices:
            record = device.generate_record()
            payload.add_record(record)
            records.append(record)
        batch_number += 1
        transmit(clients, records, batch_number, "steady", "N/A", "N/A", "N/A")
        time.sleep(random.uniform(0.1, 2))

    output = payload.format_payload()
    output_path = Path(__file__).resolve().parent.parent / "data" / "output_steady.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(output, file, indent=4)

######################################################################
# function: start_simulation_burst(device_count, sim_duration, burst_interval, burst_duration)
# task: runs the burst workload IoT simulation. The number of devices, length of simulation, burst interval, 
#       and burst duration are configurable. Number of sensor data generated per simulation is not set
# return: null 
######################################################################
def start_simulation_burst(device_count, sim_duration, burst_interval, burst_duration, clients):
    devices = [Device(f"sim-device-{i + 1:03d}") for i in range(device_count)]
    payload = Payload(batch_id="sim-batch-0001", source="iot-simulator", sim_type="burst", burst_dur=f"{burst_duration}", burst_int=f"{burst_interval}", idle_dur="N/A")
    batch_number = 0

    start_time = time.perf_counter()
    while(time.perf_counter() - start_time < sim_duration):
        burst_start_time = time.perf_counter()
        while(time.perf_counter() - burst_start_time < burst_duration):
            records = []
            for device in devices:
                record = device.generate_record()
                payload.add_record(record)
                records.append(record)
            batch_number += 1
            transmit(clients, records, batch_number, "burst", f"{burst_duration}", f"{burst_interval}", "N/A")
            time.sleep(random.uniform(0.1, 2))
        next_burst_time = burst_start_time + burst_interval
        remaining_time = next_burst_time - time.perf_counter()
        if(remaining_time > 0):
            time.sleep(remaining_time)

    output = payload.format_payload()
    output_path = Path(__file__).resolve().parent.parent / "data" / "output_burst.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(output, file, indent=4)

######################################################################
# function: start_simulation_idle(device_count, sim_duration, idle_duration)
# task: runs the burst workload IoT simulation. The number of devices, length of simulation, and idle duration
#       are configurable. Number of sensor data generated per simulation is not set
# return: null 
######################################################################
def start_simulation_idle(device_count, sim_duration, idle_duration, clients):
    devices = [Device(f"sim-device-{i + 1:03d}") for i in range(device_count)]
    payload = Payload(batch_id="sim-batch-0001", source="iot-simulator", sim_type="idle", burst_dur="N/A", burst_int="N/A", idle_dur=f"{idle_duration}")
    batch_number = 0

    start_time = time.perf_counter()
    idle_start_time = random.uniform(0, sim_duration - idle_duration)
    end_idle = idle_start_time + idle_duration
    while(time.perf_counter() - start_time < sim_duration):
        if((time.perf_counter() - start_time) < idle_start_time or (time.perf_counter() - start_time) >= end_idle):
            records = []
            for device in devices:
                record = device.generate_record()
                payload.add_record(record)
                records.append(record)
            batch_number += 1
            transmit(clients, records, batch_number, "idle", "N/A", "N/A", f"{idle_duration}")
            time.sleep(random.uniform(0.1, 2))
        else:
            remaining_idle = end_idle - (time.perf_counter() - start_time)
            time.sleep(remaining_idle)

    output = payload.format_payload()
    output_path = Path(__file__).resolve().parent.parent / "data" / "output_idle.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(output, file, indent=4)

def main():
    # config = get_configs()
    # device_count = config["device_count"]
    # sim_duration = config["simulation_duration_seconds"]
    # burst_interval = config["burst_interval_seconds"]
    # burst_duration = config["burst_duration_seconds"]
    # idle_duration = config["idle_duration_seconds"]

    configs = get_cmd_configs()
    device_count = configs.device_count
    sim_duration = configs.simulation_duration_seconds
    deployment = configs.deployment
    traffic_pattern = configs.traffic_pattern
    burst_interval = configs.burst_interval_seconds
    burst_duration = configs.burst_duration_seconds
    idle_duration = configs.idle_duration_seconds

    # -d on the command line wins; otherwise use "deployment" from config.json
    config = get_configs()
    clients = get_clients(deployment or config["deployment"], config)
    # clients = None

    if(traffic_pattern == "steady"):
        start_simulation_steady(device_count, sim_duration, clients)
    elif(traffic_pattern == "burst"):
        start_simulation_burst(device_count, sim_duration, burst_interval, burst_duration, clients)
    elif(traffic_pattern == "idle"):
        start_simulation_idle(device_count, sim_duration, idle_duration, clients)
main()
