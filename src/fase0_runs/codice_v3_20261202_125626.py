from tools.navigation import Land
from tools.navigation import PlanCoveragePath
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureThermalImage
from tools.perception import DetectPerson
from tools.mapping import GetCurrentPosition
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
        position = (waypoint[0], waypoint[1], 40)  # Assuming altitude remains 40 meters
        reached = FlyToWaypoint.call(position)['reached']
        
        if not reached:
            ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
            return "Failed to reach waypoint"

        # Step 4: Capture thermal image
        thermal_image = CaptureThermalImage.call()['thermal_image']

        # Step 5: Detect person in the thermal image
        detection_result = DetectPerson.call(thermal_image)
        person_detected = detection_result['person_detected']

        if person_detected:
            # Step 6: Get current position
            current_position = GetCurrentPosition.call()['position']

            # Step 7: Geolocate detection
            object_position = GeolocateDetection.call(thermal_image, current_position)['object_position']

            # Step 8: Record detection
            RecordDetection.call(object_position, "Person detected")

    # Step 9: Return to home base
    at_home = ReturnToHome.call()['at_home']
    if not at_home:
        return "Failed to return to home base"

    # Step 10: Land safely
    landing_ok = Land.call()['landing_ok']
    if not landing_ok:
        return "Landing failed"

    return "Mission completed successfully"

if __name__ == "__main__":
    area = [(34.0522, -118.2437), (34.0522, -118.2537), (34.0622, -118.2537), (34.0622, -118.2437)]  # Example area
    pattern = "grid"  # Example pattern
    result = process(area, pattern)
    print(result)