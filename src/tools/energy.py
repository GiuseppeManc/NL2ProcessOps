import numpy as np

# Agente di gestione dell'energia del drone (dominio "Assure" della chat del professore).


class GetBatteryLevel:
    description = {
        "description": "Get the current battery level of the drone.",
        "more details": "This tool takes no input. It returns the remaining battery charge of the drone as a percentage between 0 and 100.",
        "input_parameters": [],
        "output_parameters": ["battery_level:float"],
        "actor": "energy"
    }

    def call() -> float:
        battery_level = float(np.random.choice([80.0, 50.0, 15.0]))
        return battery_level


class EstimateRemainingFlightTime:
    description = {
        "description": "Estimate how many minutes the drone can still fly with the remaining battery.",
        "more details": "This tool takes no input. It returns the estimated remaining flight time in minutes, considering the battery level and the current consumption.",
        "input_parameters": [],
        "output_parameters": ["remaining_minutes:float"],
        "actor": "energy"
    }

    def call() -> float:
        remaining_minutes = 18.0
        return remaining_minutes
