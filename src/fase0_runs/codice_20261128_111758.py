from tools.navigation import Land
from tools.navigation import FlyToWaypoint
from tools.perception import CaptureThermalImage
from tools.perception import DetectPerson
from tools.comms import StreamVideoToOperator
from tools.comms import NotifyOperator
from tools.mapping import RecordDetection
from tools.navigation import ReturnToHome
from tools.energy import GetBatteryLevel
from tools.navigation import Hover
from tools.navigation import PlanCoveragePath
from tools.navigation import TakeOff

import numpy as np

def process(area_corners):
    # Take off and climb to 100 meters
    takeoff_ok = TakeOff.call(100)
    if not takeoff_ok:
        return "Takeoff failed"

    # Plan coverage path
    waypoints = PlanCoveragePath.call(area=area_corners, pattern='grid')
    
    for waypoint in waypoints:
        # Fly to waypoint
        reached = FlyToWaypoint.call(position=(waypoint[0], waypoint[1], 100))
        if not reached:
            return "Failed to reach waypoint"

        # Capture thermal image
        thermal_image = CaptureThermalImage.call()

        # Detect person in the thermal image
        person_detected, confidence = DetectPerson.call(image=thermal_image)

        if person_detected:
            # Hover above the detected person
            Hover.call(duration_s=60)
            # Stream video to operator
            StreamVideoToOperator.call(duration_s=60)
            # Notify operator with the position of the detected person
            NotifyOperator.call(message="Person detected", position=(waypoint[0], waypoint[1], 100))
            # Record detection
            RecordDetection.call(position=(waypoint[0], waypoint[1], 100), label="Person detected")
            break  # Exit the loop if a person is found

        # Check battery level
        battery_level = GetBatteryLevel.call()
        if battery_level < 25:
            # Return to home if battery is low
            ReturnToHome.call()
            break  # Exit the loop if returning home

    # Land the drone after completing the mission
    landing_ok = Land.call()
    if not landing_ok:
        return "Landing failed"

    return "Mission completed successfully"

if __name__ == "__main__":
    area_corners = [(45.4620, 9.1850), (45.4660, 9.1920)]
    result = process(area_corners)
    print(result)