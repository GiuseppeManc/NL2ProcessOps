from tools.navigation import TakeOff
from tools.navigation import PlanCoveragePath
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureAerialImage
from tools.perception import DetectVehicle
from tools.mapping import GeolocateDetection
from tools.navigation import ReturnToHome

def process(area, pattern='grid'):
    # Step 1: Take off the drone to a flight altitude of 40.0 meters
    takeoff_ok = TakeOff.call(altitude=40.0)
    if not takeoff_ok:
        return "Takeoff failed."

    # Step 2: Plan the coverage path
    waypoints = PlanCoveragePath.call(area=area, pattern=pattern)
    
    # Step 3: Fly to each waypoint and perform actions
    for waypoint in waypoints:
        reached = FlyToWaypoint.call(position=(waypoint[0], waypoint[1], 40.0))
        if not reached:
            return "Failed to reach waypoint."

        # Step 4: Capture aerial image
        image = CaptureAerialImage.call()

        # Step 5: Detect vehicle in the captured image
        vehicle_detected, vehicle_type = DetectVehicle.call(image=image)
        
        # Step 6: If a vehicle is detected, store its location
        if vehicle_detected:
            object_position = GeolocateDetection.call(image=image, drone_position=(waypoint[0], waypoint[1], 40.0))
            # Here you would store the object_position as needed
            print(f"Vehicle detected at {object_position} of type {vehicle_type}.")

    # Step 7: Return to home
    at_home = ReturnToHome.call()
    if not at_home:
        return "Failed to return to home."

    return "Process completed successfully."

if __name__ == "__main__":
    area = [(34.0522, -118.2437), (34.0522, -118.2537), (34.0622, -118.2537), (34.0622, -118.2437)]  # Example area
    result = process(area)
    print(result)