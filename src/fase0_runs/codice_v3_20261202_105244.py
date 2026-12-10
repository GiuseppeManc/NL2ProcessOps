from tools.navigation import Land
from tools.navigation import PlanCoveragePath
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureThermalImage
from tools.perception import DetectPerson
from tools.mapping import GeolocateDetection
from tools.navigation import ReturnToHome
from tools.navigation import TakeOff

def process(area, pattern):
    # Step 1: Take off to 40 meters
    takeoff_ok = TakeOff.call(40)
    if not takeoff_ok:
        return "Takeoff failed"

    # Step 2: Plan coverage path
    waypoints = PlanCoveragePath.call(area, pattern)['waypoints']

    # Step 3: Fly to each waypoint and capture thermal images
    for waypoint in waypoints:
        reached = FlyToWaypoint.call(waypoint)
        if not reached:
            return "Failed to reach waypoint"

        thermal_image = CaptureThermalImage.call()['thermal_image']

        # Step 4: Detect if there is a person in the thermal image
        person_detected, confidence = DetectPerson.call(thermal_image)
        
        if person_detected:
            # Step 5: Geolocate the detection
            object_position = GeolocateDetection.call(thermal_image, waypoint)['object_position']
            # You can process the object_position as needed here

    # Step 6: Return to home
    at_home = ReturnToHome.call()['at_home']
    if not at_home:
        return "Failed to return to home"

    return "Process completed successfully"

if __name__ == "__main__":
    area = [(34.0522, -118.2437), (34.0522, -118.2537), (34.0622, -118.2537), (34.0622, -118.2437)]  # Example area
    pattern = 'grid'  # Example pattern
    result = process(area, pattern)
    print(result)