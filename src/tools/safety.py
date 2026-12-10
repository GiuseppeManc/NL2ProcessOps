import numpy as np

# Agente di sicurezza (dominio "Assure" della chat del professore).


class CheckGeofence:
    description = {
        "description": "Check if a position is inside the allowed flight zone (geofence) of the mission.",
        "more details": "This tool takes as input a position as a tuple (latitude, longitude, altitude). It returns a boolean indicating if the drone is allowed to fly there (inside the geofence and outside no-fly zones).",
        "input_parameters": ["position:tuple"],
        "output_parameters": ["inside_geofence:bool"],
        "actor": "safety"
    }

    def call(position: tuple) -> bool:
        inside_geofence = True
        return inside_geofence


class EmergencyLanding:
    description = {
        "description": "Perform an emergency landing of the drone at the nearest safe spot.",
        "more details": "This tool takes no input. The drone immediately looks for the nearest safe landing spot and lands there, for example in case of critical battery or failure. It returns a boolean indicating if the landing was successful.",
        "input_parameters": [],
        "output_parameters": ["landing_ok:bool"],
        "actor": "safety"
    }

    def call() -> bool:
        landing_ok = True
        return landing_ok
