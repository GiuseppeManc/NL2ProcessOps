from tools.navigation import TakeOff
from tools.navigation import PlanCoveragePath
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureThermalImage
from tools.perception import DetectPerson
from tools.mapping import GetCurrentPosition
from tools.mapping import GeolocateDetection
from tools.mapping import RecordDetection
from tools.navigation import ReturnToHome

def process(area):
    # Step 1: Take off to 40 meters
    takeoff_ok = TakeOff.call(altitude=40)
    if not takeoff_ok:
        return "Takeoff failed"

    # Step 2: Plan coverage path
    waypoints = PlanCoveragePath.call(area=area, pattern='grid')['waypoints']

    # Step 3: Fly to each waypoint and perform tasks
    for waypoint in waypoints:
        # Fly to waypoint
        reached = FlyToWaypoint.call(position=waypoint)
        if not reached:
            ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
            return "Failed to reach waypoint"

        # Capture thermal image
        thermal_image = CaptureThermalImage.call()['thermal_image']

        # Detect person in the thermal image
        person_detected, confidence = DetectPerson.call(image=thermal_image)['person_detected'], DetectPerson.call(image=thermal_image)['confidence']

        if person_detected:
            # Get current position of the drone
            current_position = GetCurrentPosition.call()['position']

            # Geolocate the detection
            object_position = GeolocateDetection.call(image=thermal_image, drone_position=current_position)['object_position']

            # Record the detection
            detection_id = RecordDetection.call(position=object_position, label='person')['detection_id']

    # Step 4: Return to home
    at_home = ReturnToHome.call()['at_home']
    if not at_home:
        return "Failed to return to home"

    return "Mission completed successfully"

if __name__ == "__main__":
    area = [(34.0522, -118.2437), (34.0522, -118.2537), (34.0622, -118.2537), (34.0622, -118.2437)]  # Example area
    result = process(area)
    print(result)