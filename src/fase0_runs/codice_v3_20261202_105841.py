from tools.navigation import Land
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureThermalImage
from tools.perception import DetectPerson
from tools.mapping import GetCurrentPosition
from tools.mapping import GeolocateDetection
from tools.mapping import RecordDetection
from tools.comms import NotifyOperator
from tools.navigation import ReturnToHome
from tools.navigation import PlanCoveragePath
from tools.navigation import TakeOff

def process(area, pattern='grid'):
    # Step 1: Take off to 40 meters
    takeoff_ok = TakeOff.call(40)
    if not takeoff_ok:
        return "Takeoff failed"

    # Step 2: Plan coverage path
    waypoints = PlanCoveragePath.call(area, pattern)

    # Step 3: Fly to each waypoint and perform tasks
    for waypoint in waypoints:
        position = (waypoint[0], waypoint[1], 40)  # Assuming altitude remains 40 meters
        reached = FlyToWaypoint.call(position)
        
        if not reached:
            return "Failed to reach waypoint"

        # Step 4: Capture thermal image
        thermal_image = CaptureThermalImage.call()

        # Step 5: Detect person
        person_detected, confidence = DetectPerson.call(thermal_image)

        if person_detected:
            # Step 6: Get current position
            current_position = GetCurrentPosition.call()

            # Step 7: Geolocate detection
            object_position = GeolocateDetection.call(thermal_image, current_position)

            # Step 8: Record detection
            detection_id = RecordDetection.call(object_position, "Person detected")

            # Step 9: Notify operator
            notified = NotifyOperator.call(f"Person detected at {object_position}", object_position)
            if not notified:
                return "Failed to notify operator"

    # Step 10: Return to home
    at_home = ReturnToHome.call()
    if not at_home:
        return "Failed to return to home"

    return "Mission completed successfully"

if __name__ == "__main__":
    area = [(34.0522, -118.2437), (34.0522, -118.2537), (34.0622, -118.2537), (34.0622, -118.2437)]  # Example area
    result = process(area)
    print(result)