import numpy as np

# Agente di navigazione del drone (dominio "Act" / "Plan" della chat del professore).
# Convenzioni: una posizione e' una tupla (latitudine, longitudine, altitudine_m);
# un'area e' una lista di posizioni (lat, lon) che formano un poligono.


class TakeOff:
    description = {
        "description": "Take off the drone from the ground and climb to a given flight altitude.",
        "more details": "This tool takes as input the target altitude in meters. The drone lifts off from its current position and hovers at that altitude. It returns a boolean indicating if the take-off was successful.",
        "input_parameters": ["altitude:float"],
        "output_parameters": ["takeoff_ok:bool"],
        "actor": "navigation"
    }

    def call(altitude: float) -> bool:
        takeoff_ok = True
        return takeoff_ok


class Land:
    description = {
        "description": "Land the drone at its current position.",
        "more details": "This tool takes no input. The drone descends vertically and lands where it is. It returns a boolean indicating if the landing was successful.",
        "input_parameters": [],
        "output_parameters": ["landing_ok:bool"],
        "actor": "navigation"
    }

    def call() -> bool:
        landing_ok = True
        return landing_ok


class FlyToWaypoint:
    description = {
        "description": "Fly the drone to a given waypoint (geographic position).",
        "more details": "This tool takes as input a position as a tuple (latitude, longitude, altitude). The drone flies to that position avoiding obstacles. It returns a boolean indicating if the waypoint was reached.",
        "input_parameters": ["position:tuple"],
        "output_parameters": ["reached:bool"],
        "actor": "navigation"
    }

    def call(position: tuple) -> bool:
        reached = True
        return reached


class Hover:
    description = {
        "description": "Keep the drone hovering in place for a given time.",
        "more details": "This tool takes as input a duration in seconds. The drone stays still at its current position and altitude. It returns a boolean indicating if the hovering was completed.",
        "input_parameters": ["duration_s:int"],
        "output_parameters": ["hover_ok:bool"],
        "actor": "navigation"
    }

    def call(duration_s: int) -> bool:
        hover_ok = True
        return hover_ok


class ReturnToHome:
    description = {
        "description": "Return the drone to its home base (take-off point) and land.",
        "more details": "This tool takes no input. The drone flies back to the position where it took off and lands there. It returns a boolean indicating if the drone is back at the base.",
        "input_parameters": [],
        "output_parameters": ["at_home:bool"],
        "actor": "navigation"
    }

    def call() -> bool:
        at_home = True
        return at_home


class PlanCoveragePath:
    description = {
        "description": "Plan a flight path (list of waypoints) that covers a whole area, for search or surveillance.",
        "more details": "This tool takes as input an area as a list of (latitude, longitude) points forming a polygon and the pattern of the path ('grid', 'spiral' or 'perimeter'). It returns the ordered list of waypoints the drone has to visit to cover the area.",
        "input_parameters": ["area:list", "pattern:str"],
        "output_parameters": ["waypoints:list"],
        "actor": "navigation"
    }

    def call(area: list, pattern: str) -> list:
        waypoints = [(41.900, 12.500, 40.0), (41.901, 12.500, 40.0), (41.901, 12.502, 40.0)]
        return waypoints
