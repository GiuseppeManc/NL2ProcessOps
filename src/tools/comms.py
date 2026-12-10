import numpy as np

# Agente di comunicazione e cooperazione (dominio "Collaborate" della chat del professore).


class NotifyOperator:
    description = {
        "description": "Send an alert message to the human operator at the ground station, optionally with a position.",
        "more details": "This tool takes as input a text message and a position as a tuple (latitude, longitude, altitude), which can be None. It sends the alert to the operator and returns a boolean indicating if the operator acknowledged it.",
        "input_parameters": ["message:str", "position:tuple"],
        "output_parameters": ["acknowledged:bool"],
        "actor": "comms"
    }

    def call(message: str, position: tuple) -> bool:
        acknowledged = True
        return acknowledged


class StreamVideoToOperator:
    description = {
        "description": "Stream the live video of the drone camera to the operator at the ground station.",
        "more details": "This tool takes as input the duration of the stream in seconds. It returns a boolean indicating if the live stream started.",
        "input_parameters": ["duration_s:int"],
        "output_parameters": ["stream_started:bool"],
        "actor": "comms"
    }

    def call(duration_s: int) -> bool:
        stream_started = True
        return stream_started


class ShareDetectionWithSwarm:
    description = {
        "description": "Share a detection and its position with the other drones of the swarm.",
        "more details": "This tool takes as input the position of the detection as a tuple (latitude, longitude, altitude) and a label describing it. It broadcasts the information to the other drones and returns a boolean indicating if it was delivered.",
        "input_parameters": ["position:tuple", "label:str"],
        "output_parameters": ["shared:bool"],
        "actor": "comms"
    }

    def call(position: tuple, label: str) -> bool:
        shared = True
        return shared
