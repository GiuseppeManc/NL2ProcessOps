from tools.navigation import FlyToWaypoint
from tools.perception import CaptureAerialImage
from tools.perception import DetectPerson
from tools.mapping import GetCurrentPosition
from tools.mapping import GeolocateDetection
from tools.mapping import RecordDetection
from tools.navigation import ReturnToHome
from tools.navigation import PlanCoveragePath
from tools.navigation import TakeOff

def process(area, pattern='grid'):
    # Step 1: Take off to 40 meters
    takeoff_ok = TakeOff.call(40)[0]
    if not takeoff_ok:
        return "Takeoff failed"

    # Step 2: Plan coverage path
    waypoints = PlanCoveragePath.call(area, pattern)[0]

    # Step 3: Fly to each waypoint and perform tasks
    for waypoint in waypoints:
        position = (waypoint[0], waypoint[1], 40)  # Assuming altitude remains 40 meters
        reached = FlyToWaypoint.call(position)[0]
        if not reached:
            ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
            return "Failed to reach waypoint"

        # Step 4: Capture aerial image
        image = CaptureAerialImage.call()[0]

        # Step 5: Detect person in the image
        person_detected, confidence = DetectPerson.call(image)

        if person_detected:
            # Step 6: Get current position
            current_position = GetCurrentPosition.call()[0]

            # Step 7: Geolocate detection
            object_position = GeolocateDetection.call(image, current_position)[0]

            # Step 8: Record detection
            RecordDetection.call(object_position, "person")[0]

    # Step 9: Return to home
    at_home = ReturnToHome.call()[0]
    if not at_home:
        return "Failed to return to home"

    return "Mission completed successfully"

if __name__ == "__main__":
    area = [(34.0522, -118.2437), (34.0522, -118.2537), (34.0622, -118.2537), (34.0622, -118.2437)]  # Example area
    result = process(area)
    print(result)
