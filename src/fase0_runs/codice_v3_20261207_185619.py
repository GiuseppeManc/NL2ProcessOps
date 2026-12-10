from tools.navigation import TakeOff
from tools.navigation import FlyToWaypoint
from tools.navigation import Hover
from tools.comms import StreamVideoToOperator
from tools.navigation import ReturnToHome

def process(target_altitude: float, waypoint: tuple, hover_duration: int, stream_duration: int):
    # Step 1: Take Off
    takeoff_ok = TakeOff.call(altitude=target_altitude)
    if not takeoff_ok:
        return "Takeoff failed"

    # Step 2: Fly to Waypoint
    reached = FlyToWaypoint.call(position=waypoint)
    if not reached:
        ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
        return "Failed to reach waypoint"

    # Step 3: Hover
    hover_ok = Hover.call(duration_s=hover_duration)
    if not hover_ok:
        ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
        return "Hovering failed"

    # Step 4: Stream Video to Operator
    stream_started = StreamVideoToOperator.call(duration_s=stream_duration)
    if not stream_started:
        ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
        return "Failed to start video stream"

    # Step 5: Return to Home
    at_home = ReturnToHome.call()
    if not at_home:
        return "Failed to return to home"

    return "Process completed successfully"

if __name__ == "__main__":
    altitude = 40.0  # in meters
    waypoint = (41.90, 12.50)  # latitude, longitude
    hover_duration = 200  # in seconds
    stream_duration = 200  # in seconds

    result = process(altitude, waypoint, hover_duration, stream_duration)
    print(result)