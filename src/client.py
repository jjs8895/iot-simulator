#########################################################
# File: client.py
# Author: Job Sava
# Date: 10/20/2026
#
# Description: Transmission logic
#########################################################

import requests

class Client:
    def __init__(self, deployment):
        self.deployment = deployment

    def send_payload(self, payload):
        response = requests.post(self.deployment, json=payload, timeout=10)
        response.raise_for_status()
        return response