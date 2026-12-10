from tools.navigation import TakeOff
from tools.navigation import PlanCoveragePath
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureThermalImage
from tools.perception import DetectPerson
from tools.mapping import GetCurrentPosition
from tools.mapping import GeolocateDetection
from tools.mapping import RecordDetection
from tools.navigation import ReturnToHome

def process(area, pattern='grid'):
    # Step 1: Take off to 40 meters
    takeoff_ok = TakeOff.call(altitude=40)
    if not takeoff_ok:
        return "Takeoff failed."

    # Step 2: Plan coverage path
    waypoints = PlanCoveragePath.call(area=area, pattern=pattern)

    # Step 3: Fly to each waypoint and perform tasks
    for waypoint in waypoints:
        reached = FlyToWaypoint.call(position=waypoint)
        if not reached:
            ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
            return "Failed to reach waypoint."

        # Step 4: Capture thermal image
        thermal_image = CaptureThermalImage.call()

        # Step 5: Detect person in the thermal image
        person_detected, confidence = DetectPerson.call(image=thermal_image)['person_detected', 'confidence']
        
        if person_detected:
            # Step 6: Get current position
            current_position = GetCurrentPosition.call()

            # Step 7: Geolocate detection
            object_position = GeolocateDetection.call(image=thermal_image, drone_position=current_position)

            # Step 8: Record detection
            detection_id = RecordDetection.call(position=object_position, label='person')

    # Step 9: Return to home base
    at_home = ReturnToHome.call()
    if not at_home:
        return "Failed to return to home base."

    return "Mission completed successfully."

if __name__ == "__main__":
    area = [(34.0522, -118.2437), (34.0522, -118.2537), (34.0622, -118.2537), (34.0622, -118.2437)]  # Example area
    result = process(area)
    print(result)