from tools.navigation import Land
from tools.navigation import PlanCoveragePath
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureThermalImage
from tools.perception import DetectPerson
from tools.mapping import GeolocateDetection
from tools.mapping import RecordDetection
from tools.navigation import ReturnToHome
from tools.navigation import TakeOff

def process(area, pattern):
    # Step 1: Take off to 40 meters
    takeoff_ok = TakeOff.call(40)
    if not takeoff_ok:
        return "Takeoff failed"

    # Step 2: Plan coverage path
    waypoints = PlanCoveragePath.call(area, pattern)['waypoints']

    # Step 3: Fly to each waypoint and perform tasks
    for waypoint in waypoints:
        reached = FlyToWaypoint.call(waypoint)
        if not reached:
            return "Failed to reach waypoint"

        # Step 4: Capture thermal image
        thermal_image = CaptureThermalImage.call()['thermal_image']

        # Step 5: Detect person in the thermal image
        person_detected, confidence = DetectPerson.call(thermal_image)
        
        if person_detected:
            # Step 6: Geolocate detection
            drone_position = waypoint + (40,)  # Assuming altitude is 40 meters
            object_position = GeolocateDetection.call(thermal_image, drone_position)['object_position']
            
            # Step 7: Store position on mission map
            RecordDetection.call(object_position, "person")

    # Step 8: Return to home base and land
    at_home = ReturnToHome.call()['at_home']
    if not at_home:
        return "Failed to return to home base"

    landing_ok = Land.call()['landing_ok']
    if not landing_ok:
        return "Landing failed"

    return "Mission completed successfully"

if __name__ == "__main__":
    area = [(34.0522, -118.2437), (34.0522, -118.2537), (34.0622, -118.2537), (34.0622, -118.2437)]  # Example area
    pattern = "grid"  # Example pattern
    result = process(area, pattern)
    print(result)