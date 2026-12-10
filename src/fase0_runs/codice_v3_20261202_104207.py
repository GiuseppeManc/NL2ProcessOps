from tools.navigation import TakeOff
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureAerialImage
from tools.perception import DetectVehicle
from tools.mapping import GeolocateDetection
from tools.navigation import ReturnToHome
from tools.navigation import Land
from tools.navigation import PlanCoveragePath
from tools.mapping import RecordDetection
from tools.mapping import GetCurrentPosition

def process(area, pattern='grid'):
    # Step 1: Take off to 40.0 meters
    takeoff_ok = TakeOff.call(altitude=40.0)
    if not takeoff_ok:
        return "Takeoff failed"

    # Step 2: Plan coverage path
    waypoints = PlanCoveragePath.call(area=area, pattern=pattern)['waypoints']

    # Step 3: Fly to each waypoint and perform tasks
    for waypoint in waypoints:
        reached = FlyToWaypoint.call(position=(waypoint[0], waypoint[1], 40.0))['reached']
        if not reached:
            return "Failed to reach waypoint"

        # Step 4: Capture aerial image
        image = CaptureAerialImage.call()['image']

        # Step 5: Detect vehicle
        detection_result = DetectVehicle.call(image=image)
        vehicle_detected = detection_result['vehicle_detected']
        
        if vehicle_detected:
            # Step 6: Geolocate detection
            drone_position = GetCurrentPosition.call()['position']
            object_position = GeolocateDetection.call(image=image, drone_position=drone_position)['object_position']
            
            # Step 7: Record detection
            RecordDetection.call(position=object_position, label='vehicle')

    # Step 8: Return to home base
    at_home = ReturnToHome.call()['at_home']
    if not at_home:
        return "Failed to return to home base"

    # Step 9: Land
    landing_ok = Land.call()['landing_ok']
    if not landing_ok:
        return "Landing failed"

    return "Mission completed successfully"

if __name__ == "__main__":
    area = [(34.0, -118.0), (34.0, -117.5), (34.5, -117.5), (34.5, -118.0)]  # Example area
    result = process(area)
    print(result)