import numpy as np

# Agente di mappatura / geospaziale del drone (dominio "Understand" / "Plan" della chat del professore).


class GetCurrentPosition:
    description = {
        "description": "Get the current GPS position of the drone.",
        "more details": "This tool takes no input. It returns the current position of the drone as a tuple (latitude, longitude, altitude).",
        "input_parameters": [],
        "output_parameters": ["position:tuple"],
        "actor": "mapping"
    }

    def call() -> tuple:
        position = (41.9005, 12.5010, 40.0)
        return position


class RecordDetection:
    description = {
        "description": "Record a detection (person, vehicle, anomaly) with its geographic position on the mission map.",
        "more details": "This tool takes as input the position of the detection as a tuple (latitude, longitude, altitude) and a label describing what was detected. It stores the detection on the shared map and returns its identifier.",
        "input_parameters": ["position:tuple", "label:str"],
        "output_parameters": ["detection_id:str"],
        "actor": "mapping"
    }

    def call(position: tuple, label: str) -> str:
        detection_id = "DET-001"
        return detection_id


class SplitAreaIntoSectors:
    description = {
        "description": "Split a search area into smaller sectors, one for each drone.",
        "more details": "This tool takes as input an area as a list of (latitude, longitude) points and the number of sectors. It returns a list of sectors, each one being an area (list of points), so that several drones can cover the area in parallel.",
        "input_parameters": ["area:list", "number_of_sectors:int"],
        "output_parameters": ["sectors:list"],
        "actor": "mapping"
    }

    def call(area: list, number_of_sectors: int) -> list:
        sectors = [area for _ in range(number_of_sectors)]
        return sectors


class ComputeCoverage:
    description = {
        "description": "Compute the percentage of an area already covered (explored) by the drones.",
        "more details": "This tool takes as input the area as a list of (latitude, longitude) points and the list of waypoints already visited. It returns the covered percentage of the area, between 0 and 100.",
        "input_parameters": ["area:list", "visited_waypoints:list"],
        "output_parameters": ["coverage_percentage:float"],
        "actor": "mapping"
    }

    def call(area: list, visited_waypoints: list) -> float:
        coverage_percentage = 100.0
        return coverage_percentage


class GeolocateDetection:
    description = {
        "description": "Compute the geographic position of an object detected in an aerial image.",
        "more details": "This tool takes as input the image in which the object was detected (numpy matrix) and the current position of the drone as a tuple (latitude, longitude, altitude). It returns the estimated geographic position of the detected object as a tuple (latitude, longitude, altitude).",
        "input_parameters": ["image:np.matrix", "drone_position:tuple"],
        "output_parameters": ["object_position:tuple"],
        "actor": "mapping"
    }

    def call(image: np.matrix, drone_position: tuple) -> tuple:
        object_position = (drone_position[0] + 0.0001, drone_position[1] + 0.0001, 0.0)
        return object_position
