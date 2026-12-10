from tools.safety import CheckGeofence
from tools.navigation import PlanCoveragePath
from tools.navigation import TakeOff
from tools.navigation import FlyToWaypoint
from tools.navigation import ReturnToHome
from tools.navigation import Land

def process(position, area_corners, altitude=100):
    # Check if the position is inside the geofence
    inside_geofence = CheckGeofence.call(position=position)['inside_geofence']
    
    if inside_geofence:
        # Plan the flight path
        waypoints = PlanCoveragePath.call(area=area_corners, pattern='grid')['waypoints']
        
        # Take off to the specified altitude
        takeoff_ok = TakeOff.call(altitude=altitude)['takeoff_ok']
        
        if takeoff_ok:
            # Fly to each waypoint
            for waypoint in waypoints:
                reached = FlyToWaypoint.call(position=(waypoint[0], waypoint[1], altitude))['reached']
                if not reached:
                    print("Failed to reach waypoint:", waypoint)
                    return
            
            # Hover for 30 minutes
            print("Hovering for 30 minutes...")
            # Simulating hover time
            import time
            time.sleep(1800)  # 30 minutes in seconds
            
            # Return to home base
            at_home = ReturnToHome.call()['at_home']
            if at_home:
                # Land the drone
                landing_ok = Land.call()['landing_ok']
                if landing_ok:
                    print("Landing successful.")
                else:
                    print("Landing failed.")
            else:
                print("Failed to return to home base.")
        else:
            print("Takeoff failed.")
    else:
        print("Position is outside the geofence. Mission aborted.")

if __name__ == "__main__":
    position = (45.4620, 9.1850, 0)
    area_corners = [(45.4620, 9.1850), (45.4660, 9.1920)]
    process(position, area_corners)