from tools.navigation import TakeOff
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureAerialImage
from tools.perception import DetectPerson
from tools.mapping import RecordDetection
from tools.navigation import ReturnToHome
from tools.comms import NotifyOperator
from tools.navigation import PlanCoveragePath

def process(area_corners):
    # Define the area for coverage path
    area = [
        (area_corners[0][0], area_corners[0][1]),
        (area_corners[0][0], area_corners[1][1]),
        (area_corners[1][0], area_corners[1][1]),
        (area_corners[1][0], area_corners[0][1])
    ]
    
    # Step 1: Take off to 50 meters
    takeoff_ok = TakeOff.call(50.0)
    if not takeoff_ok:
        return "Takeoff failed"

    # Step 2: Plan coverage path
    waypoints = PlanCoveragePath.call(area, 'grid')
    
    # Step 3: Fly to each waypoint and perform tasks
    for waypoint in waypoints:
        position = (waypoint[0], waypoint[1], 50.0)  # Altitude is constant at 50 meters
        
        # Fly to waypoint
        reached = FlyToWaypoint.call(position)
        if not reached:
            return "Failed to reach waypoint"

        # Capture aerial image
        image = CaptureAerialImage.call()

        # Detect person in the image
        person_detected, confidence = DetectPerson.call(image)

        if person_detected:
            # Record detection
            detection_id = RecordDetection.call(position, "person")
            # Notify operator
            NotifyOperator.call(f"Person detected at {position}", position)

    # Step 4: Return to home
    at_home = ReturnToHome.call()
    if not at_home:
        return "Failed to return to home"

    return "Mission completed successfully"

if __name__ == "__main__":
    area_corners = [(45.4620, 9.1850), (45.4660, 9.1920)]
    result = process(area_corners)
    print(result)