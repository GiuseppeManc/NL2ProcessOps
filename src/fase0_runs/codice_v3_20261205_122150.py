from tools.navigation import Land
from tools.navigation import PlanCoveragePath
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureThermalImage
from tools.perception import DetectPerson
from tools.mapping import GetCurrentPosition
from tools.mapping import GeolocateDetection
from tools.mapping import RecordDetection
from tools.comms import NotifyOperator
from tools.navigation import ReturnToHome
from tools.navigation import TakeOff

def process(area, pattern):
    # Step 1: Take off the drone
    takeoff_ok = TakeOff.call(40.0)
    if not takeoff_ok:
        return "Takeoff failed"

    # Step 2: Plan the coverage path
    waypoints = PlanCoveragePath.call(area, pattern)

    # Step 3: Fly to each waypoint and perform tasks
    for waypoint in waypoints:
        reached = FlyToWaypoint.call(waypoint)
        if not reached:
            ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
            return "Failed to reach waypoint"

        # Step 4: Capture thermal image
        thermal_image = CaptureThermalImage.call()

        # Step 5: Detect person in the thermal image
        person_detected, confidence = DetectPerson.call(thermal_image)

        if person_detected:
            # Step 6: Get current position of the drone
            current_position = GetCurrentPosition.call()

            # Step 7: Geolocate the detection
            object_position = GeolocateDetection.call(thermal_image, current_position)

            # Step 8: Record the detection
            detection_id = RecordDetection.call(object_position, "person detected")

            # Step 9: Notify the operator
            notified = NotifyOperator.call(f"Person detected with ID: {detection_id}", object_position)

            if not notified:
                ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
                return "Failed to notify operator"

    # Step 10: Return to home
    at_home = ReturnToHome.call()
    if not at_home:
        return "Failed to return to home"

    # Step 11: Land the drone
    landing_ok = Land.call()
    if not landing_ok:
        return "Landing failed"

    return "Mission completed successfully"

if __name__ == "__main__":
    area = [(34.0, -118.0), (34.0, -117.0), (33.0, -117.0), (33.0, -118.0)]  # Example area
    pattern = "grid"  # Example pattern
    result = process(area, pattern)
    print(result)