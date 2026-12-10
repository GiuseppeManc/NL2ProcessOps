from tools.navigation import TakeOff
from tools.navigation import FlyToWaypoint
from tools.navigation import Hover
from tools.comms import StreamVideoToOperator
from tools.navigation import ReturnToHome

def process(target_altitude: float, waypoint: tuple, hover_duration: int, stream_duration: int):
    # Step 1: Take Off
    takeoff_result = TakeOff.call(altitude=target_altitude)
    
    if not takeoff_result['takeoff_ok']:
        return "Takeoff failed."

    # Step 2: Fly to Waypoint
    fly_result = FlyToWaypoint.call(position=(waypoint[0], waypoint[1], target_altitude))
    
    if not fly_result['reached']:
        ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
        return "Failed to reach the waypoint."

    # Step 3: Hover
    hover_result = Hover.call(duration_s=hover_duration)
    
    if not hover_result['hover_ok']:
        ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
        return "Hovering failed."

    # Step 4: Stream Video to Operator
    stream_result = StreamVideoToOperator.call(duration_s=stream_duration)
    
    if not stream_result['stream_started']:
        ReturnToHome.call()  # rientro aggiunto dal controllo di sicurezza
        return "Failed to start video stream."

    # Step 5: Return to Home
    return_result = ReturnToHome.call()
    
    if not return_result['at_home']:
        return "Failed to return to home."

    return "Process completed successfully."

if __name__ == "__main__":
    altitude = 40.0  # Target altitude in meters
    waypoint = (41.90, 12.50)  # Latitude and Longitude
    hover_duration = 200  # Hover duration in seconds
    stream_duration = 200  # Stream duration in seconds
    
    result = process(altitude, waypoint, hover_duration, stream_duration)
    print(result)