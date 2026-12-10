from tools.navigation import TakeOff
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureAerialImage
from tools.perception import DetectVehicle
from tools.mapping import GetCurrentPosition
from tools.mapping import GeolocateDetection
from tools.mapping import RecordDetection
from tools.navigation import ReturnToHome
from tools.navigation import PlanCoveragePath

def process(area, pattern):
    # Step 1: Take off to 40.0 meters
    takeoff_ok = TakeOff.call(altitude=40.0)
    if not takeoff_ok:
        return "Takeoff failed."

    # Step 2: Plan coverage path
    waypoints = PlanCoveragePath.call(area=area, pattern=pattern)

    # Step 3: Fly to each waypoint and perform tasks
    for waypoint in waypoints:
        # Fly to waypoint
        reached = FlyToWaypoint.call(position=(waypoint[0], waypoint[1], 40.0))
        if not reached:
            ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
            return "Failed to reach waypoint."

        # Capture aerial image
        image = CaptureAerialImage.call()

        # Detect vehicle
        vehicle_detected, vehicle_type = DetectVehicle.call(image=image)

        if vehicle_detected:
            # Get current position
            current_position = GetCurrentPosition.call()

            # Geolocate detection
            object_position = GeolocateDetection.call(image=image, drone_position=current_position)

            # Record detection
            RecordDetection.call(position=object_position, label=vehicle_type)

    # Step 4: Return to home
    at_home = ReturnToHome.call()
    if not at_home:
        return "Failed to return to home."

    return "Mission completed successfully."

if __name__ == "__main__":
    area = [(34.0, -118.0), (34.0, -117.0), (33.0, -117.0), (33.0, -118.0)]  # Example area
    pattern = "grid"  # Example pattern
    result = process(area, pattern)
    print(result)