from tools.navigation import TakeOff
from tools.navigation import PlanCoveragePath
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureThermalImage
from tools.perception import DetectPerson
from tools.mapping import GetCurrentPosition
from tools.mapping import GeolocateDetection
from tools.mapping import RecordDetection
from tools.comms import NotifyOperator
from tools.navigation import ReturnToHome

def process(area, pattern):
    # Step 1: Take off to 40 meters
    takeoff_ok = TakeOff.call(altitude=40)
    if not takeoff_ok:
        return "Takeoff failed."

    # Step 2: Plan coverage path
    waypoints = PlanCoveragePath.call(area=area, pattern=pattern)['waypoints']

    # Step 3: Fly to each waypoint and perform tasks
    for waypoint in waypoints:
        reached = FlyToWaypoint.call(position=(waypoint[0], waypoint[1], 40))['reached']
        if not reached:
            ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
            return "Failed to reach waypoint."

        # Step 4: Capture thermal image
        thermal_image = CaptureThermalImage.call()['thermal_image']

        # Step 5: Detect person
        person_detected, confidence = DetectPerson.call(image=thermal_image)['person_detected'], DetectPerson.call(image=thermal_image)['confidence']

        if person_detected:
            # Step 6: Get current position
            current_position = GetCurrentPosition.call()['position']

            # Step 7: Geolocate detection
            object_position = GeolocateDetection.call(image=thermal_image, drone_position=current_position)['object_position']

            # Step 8: Record detection
            detection_id = RecordDetection.call(position=object_position, label="Person")['detection_id']

            # Step 9: Notify operator
            notified = NotifyOperator.call(message=f"Person detected with ID: {detection_id}", position=object_position)['acknowledged']
            if not notified:
                ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
                return "Failed to notify operator."

    # Step 10: Return to home
    at_home = ReturnToHome.call()['at_home']
    if not at_home:
        return "Failed to return to home."

    return "Mission completed successfully."

if __name__ == "__main__":
    area = [(34.0522, -118.2437), (34.0522, -118.2537), (34.0622, -118.2537), (34.0622, -118.2437)]  # Example area
    pattern = "grid"  # Example pattern
    result = process(area, pattern)
    print(result)