import numpy as np

# Agente di percezione del drone (dominio "Sense" / "Understand" della chat del professore).


class CaptureAerialImage:
    description = {
        "description": "Capture an aerial photo of the area below the drone with the RGB camera.",
        "more details": "This tool takes no input and returns the image captured by the drone's visible-light (RGB) camera as a numpy matrix. Works in daylight.",
        "input_parameters": [],
        "output_parameters": ["image:np.matrix"],
        "actor": "perception"
    }

    def call() -> np.matrix:
        image = np.matrix([[1, 2], [3, 4]])
        return image


class CaptureThermalImage:
    description = {
        "description": "Capture a thermal (infrared) image of the area below the drone, to detect heat sources such as people at night.",
        "more details": "This tool takes no input and returns the image captured by the drone's thermal camera as a numpy matrix. Works also at night and through light vegetation.",
        "input_parameters": [],
        "output_parameters": ["thermal_image:np.matrix"],
        "actor": "perception"
    }

    def call() -> np.matrix:
        thermal_image = np.matrix([[30, 31], [36, 30]])
        return thermal_image


class DetectPerson:
    description = {
        "description": "Detect if there is a person in an aerial or thermal image.",
        "more details": "This tool takes as input an image (RGB or thermal) as a numpy matrix. It returns a boolean indicating if a person was detected and the confidence of the detection between 0 and 1.",
        "input_parameters": ["image:np.matrix"],
        "output_parameters": ["person_detected:bool", "confidence:float"],
        "actor": "perception"
    }

    def call(image: np.matrix) -> tuple:
        person_detected = bool(np.random.choice([True, False], p=[0.2, 0.8]))
        confidence = 0.87 if person_detected else 0.0
        return person_detected, confidence


class DetectVehicle:
    description = {
        "description": "Detect if there is a vehicle (car, truck, motorbike) in an aerial image.",
        "more details": "This tool takes as input an image as a numpy matrix. It returns a boolean indicating if a vehicle was detected and the type of vehicle.",
        "input_parameters": ["image:np.matrix"],
        "output_parameters": ["vehicle_detected:bool", "vehicle_type:str"],
        "actor": "perception"
    }

    def call(image: np.matrix) -> tuple:
        vehicle_detected = bool(np.random.choice([True, False], p=[0.2, 0.8]))
        vehicle_type = "car" if vehicle_detected else ""
        return vehicle_detected, vehicle_type


class TrackTarget:
    description = {
        "description": "Follow a moving target (person or vehicle) with the drone, keeping it in the camera view.",
        "more details": "This tool takes as input the last known position of the target as a tuple (latitude, longitude, altitude). The drone follows the target and returns its updated position.",
        "input_parameters": ["target_position:tuple"],
        "output_parameters": ["target_position:tuple"],
        "actor": "perception"
    }

    def call(target_position: tuple) -> tuple:
        return target_position


class DetectObstacle:
    description = {
        "description": "Detect obstacles (trees, power lines, buildings, other aircraft) in an aerial image.",
        "more details": "This tool takes as input an image as a numpy matrix. It returns a boolean indicating if an obstacle was detected and the type of obstacle.",
        "input_parameters": ["image:np.matrix"],
        "output_parameters": ["obstacle_detected:bool", "obstacle_type:str"],
        "actor": "perception"
    }

    def call(image: np.matrix) -> tuple:
        obstacle_detected = bool(np.random.choice([True, False], p=[0.1, 0.9]))
        obstacle_type = "tree" if obstacle_detected else ""
        return obstacle_detected, obstacle_type
