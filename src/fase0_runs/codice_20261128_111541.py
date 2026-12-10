from tools.navigation import TakeOff
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureThermalImage
from tools.perception import DetectPerson
from tools.perception import DetectVehicle
from tools.mapping import RecordDetection
from tools.comms import NotifyOperator
from tools.navigation import PlanCoveragePath
from tools.navigation import ReturnToHome

def process(area_corners, altitude=100.0):
    # Take off to the specified altitude
    takeoff_ok = TakeOff.call(altitude=altitude)
    if not takeoff_ok:
        return "Takeoff failed."

    # Plan the coverage path
    waypoints = PlanCoveragePath.call(area=area_corners, pattern='grid')
    
    # Initialize battery level (assuming a function to check battery level)
    battery_level = 100  # Placeholder for battery level check

    for waypoint in waypoints:
        # Check battery level before proceeding
        if battery_level < 25:
            ReturnToHome.call()
            return "Battery level below 25%. Returning to home."

        # Fly to the waypoint
        reached = FlyToWaypoint.call(position=(waypoint[0], waypoint[1], altitude))
        if not reached:
            return "Failed to reach waypoint."

        # Capture thermal image
        thermal_image = CaptureThermalImage.call()

        # Detect persons and vehicles
        person_detected, person_confidence = DetectPerson.call(image=thermal_image)
        vehicle_detected, vehicle_type = DetectVehicle.call(image=thermal_image)

        # Record detection if any target is detected
        if person_detected:
            detection_id = RecordDetection.call(position=(waypoint[0], waypoint[1], altitude), label='Person')
            NotifyOperator.call(message=f"Person detected at {waypoint}", position=(waypoint[0], waypoint[1], altitude))

        if vehicle_detected:
            detection_id = RecordDetection.call(position=(waypoint[0], waypoint[1], altitude), label=f'Vehicle: {vehicle_type}')
            NotifyOperator.call(message=f"Vehicle detected at {waypoint}", position=(waypoint[0], waypoint[1], altitude))

    return "Coverage completed."

if __name__ == "__main__":
    area_corners = [(45.4620, 9.1850), (45.4660, 9.1920)]
    result = process(area_corners)
    print(result)