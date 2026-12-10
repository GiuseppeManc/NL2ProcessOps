from tools.navigation import PlanCoveragePath
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureAerialImage
from tools.perception import DetectVehicle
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
        reached = FlyToWaypoint.call(waypoint)
        if not reached:
            return "Failed to reach waypoint"

        # Step 4: Capture aerial image
        image = CaptureAerialImage.call()['image']

        # Step 5: Detect vehicle
        vehicle_detected, vehicle_type = DetectVehicle.call(image)['vehicle_detected'], DetectVehicle.call(image)['vehicle_type']

        if vehicle_detected:
            # Step 6: Get current position
            current_position = GetCurrentPosition.call()['position']

            # Step 7: Geolocate detection
            object_position = GeolocateDetection.call(image, current_position)['object_position']

            # Step 8: Record detection
            detection_id = RecordDetection.call(object_position, vehicle_type)['detection_id']
        else:
            # Continue to next waypoint if no vehicle detected
            continue

    # Step 9: Return to home
    at_home = ReturnToHome.call()['at_home']
    if not at_home:
        return "Failed to return to home"

    return "Mission completed successfully"

if __name__ == "__main__":
    area = [(34.0522, -118.2437), (34.0522, -118.2537), (34.0622, -118.2537), (34.0622, -118.2437)]  # Example area
    pattern = "grid"  # Example pattern
    result = process(area, pattern)
    print(result)