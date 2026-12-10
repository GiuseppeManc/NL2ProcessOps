from tools.navigation import TakeOff
from tools.navigation import FlyToWaypoint
from tools.navigation import Hover
from tools.perception import CaptureAerialImage
from tools.perception import DetectPerson
from tools.perception import DetectVehicle
from tools.navigation import ReturnToHome
from tools.comms import NotifyOperator

def process():
    # Step 1: Take off to 100 meters
    takeoff_ok = TakeOff.call(altitude=100)
    if not takeoff_ok:
        return "Takeoff failed"

    # Step 2: Fly to waypoint
    waypoint = (45.4640, 9.1885, 100)  # (latitude, longitude, altitude)
    reached = FlyToWaypoint.call(position=waypoint)
    if not reached:
        return "Failed to reach waypoint"

    # Step 3: Hover for 30 seconds
    hover_ok = Hover.call(duration_s=30)
    if not hover_ok:
        return "Hovering failed"

    # Step 4: Capture aerial image
    image = CaptureAerialImage.call()

    # Step 5: Detect person
    person_detected, confidence = DetectPerson.call(image=image)
    if person_detected:
        NotifyOperator.call(message="Person detected!", position=waypoint)

    # Step 6: Detect vehicle
    vehicle_detected, vehicle_type = DetectVehicle.call(image=image)
    if vehicle_detected:
        NotifyOperator.call(message=f"Vehicle detected: {vehicle_type}", position=waypoint)

    # Step 7: Return to home
    at_home = ReturnToHome.call()
    if not at_home:
        return "Failed to return to home"

    return "Process completed successfully"

if __name__ == "__main__":
    result = process()
    print(result)