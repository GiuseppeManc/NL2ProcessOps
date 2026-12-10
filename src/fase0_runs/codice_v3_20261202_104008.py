from tools.navigation import TakeOff
from tools.navigation import PlanCoveragePath
from tools.navigation import FlyToWaypoint
from tools.navigation import ReturnToHome

def process(area, pattern='grid', altitude=40.0):
    # Step 1: Take Off
    takeoff_ok = TakeOff.call(altitude=altitude)
    if not takeoff_ok:
        return "Takeoff failed."

    # Step 2: Plan Coverage Path
    waypoints = PlanCoveragePath.call(area=area, pattern=pattern)
    
    # Step 3: Fly to each waypoint
    for waypoint in waypoints:
        reached = FlyToWaypoint.call(position=(waypoint[0], waypoint[1], altitude))
        if not reached:
            return "Failed to reach waypoint: {}".format(waypoint)

    # Step 4: Return to Home
    at_home = ReturnToHome.call()
    if not at_home:
        return "Failed to return to home."

    return "Mission completed successfully."

if __name__ == "__main__":
    # Example area defined as a list of (latitude, longitude) tuples
    area = [(34.0, -118.0), (34.0, -117.0), (33.0, -117.0), (33.0, -118.0)]
    result = process(area)
    print(result)