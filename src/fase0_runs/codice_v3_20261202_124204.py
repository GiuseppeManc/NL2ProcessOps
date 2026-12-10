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
    # Step 1: Take Off
    takeoff_ok = TakeOff.call(altitude=40)
    if not takeoff_ok:
        return "Takeoff failed"

    # Step 2: Plan Coverage Path
    waypoints = PlanCoveragePath.call(area=area, pattern=pattern).get('waypoints')

    # Step 3: Fly to each waypoint and perform tasks
    for waypoint in waypoints:
        reached = FlyToWaypoint.call(position=(waypoint[0], waypoint[1], 40)).get('reached')
        if not reached:
            return "Failed to reach waypoint"

        # Step 4: Capture Aerial Image
        image = CaptureAerialImage.call().get('image')

        # Step 5: Detect Vehicle
        vehicle_detected, vehicle_type = DetectVehicle.call(image=image).get('vehicle_detected', 'vehicle_type')

        if vehicle_detected:
            # Step 6: Get Current Position
            current_position = GetCurrentPosition.call().get('position')

            # Step 7: Geolocate Detection
            object_position = GeolocateDetection.call(image=image, drone_position=current_position).get('object_position')

            # Step 8: Record Detection
            detection_id = RecordDetection.call(position=object_position, label=vehicle_type).get('detection_id')
        
        # Continue to the next waypoint (if no vehicle detected, just continue)
    
    # Step 9: Return to Home
    at_home = ReturnToHome.call().get('at_home')
    if not at_home:
        return "Failed to return to home"

    return "Mission completed successfully"

if __name__ == "__main__":
    area = [(34.0522, -118.2437), (34.0522, -118.2537), (34.0622, -118.2537), (34.0622, -118.2437)]  # Example area
    pattern = 'grid'  # Example pattern
    result = process(area, pattern)
    print(result)