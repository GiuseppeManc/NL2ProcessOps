from tools.navigation import TakeOff
from tools.navigation import PlanCoveragePath
from tools.perception import CaptureAerialImage
from tools.perception import DetectPerson
from tools.comms import NotifyOperator
from tools.navigation import ReturnToHome

def process(area_corners):
    # Step 1: Take off to 100 meters
    takeoff_ok = TakeOff.call(100)
    if not takeoff_ok:
        return "Takeoff failed"

    # Step 2: Plan coverage path
    waypoints = PlanCoveragePath.call(area=area_corners, pattern='grid')
    
    # Step 3: Fly to each waypoint and perform tasks
    for waypoint in waypoints:
        FlyToWaypoint.call(waypoint)
        
        # Step 4: Capture aerial image
        image = CaptureAerialImage.call()
        
        # Step 5: Detect person in the image
        person_detected, confidence = DetectPerson.call(image)
        
        if person_detected:
            # Step 6: Hover above the person
            Hover.call()
            
            # Step 7: Stream video to operator
            StreamVideoToOperator.call()
            
            # Step 8: Notify operator with the position of the detected person
            NotifyOperator.call(message="Person detected", position=waypoint)
        
        # If no person detected, continue to next waypoint
        continue

    # Step 9: Return to home
    at_home = ReturnToHome.call()
    if not at_home:
        return "Failed to return home"

    return "Process completed successfully"

if __name__ == "__main__":
    area_corners = [(45.4620, 9.1850), (45.4660, 9.1920)]
    result = process(area_corners)
    print(result)