# =====================================================
# Rover Control Panel (Flask + GPIO)
# =====================================================

from flask import Flask, render_template, request, jsonify
import RPi.GPIO as GPIO
import psutil
import socket
import threading
import time
import os
import Balance
import gps_module
gps_module.start_gps()


# -----------------------------------------------------
# Flask Setup
# -----------------------------------------------------
app = Flask(__name__)

# -----------------------------------------------------
# GPIO Setup (only once)
# -----------------------------------------------------
if os.environ.get('WERKZEUG_RUN_MAIN') == 'true' or not hasattr(GPIO, '_initialized'):
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)

    # Left Motor Pins
    AIN1 = 23
    AIN2 = 24
    APWM = 12
    # Right Motor Pins
    BIN1 = 27
    BIN2 = 17
    # GPIO 13 drives the camera-leveling motor (Balance.py), so the right motor's
    # speed is not controlled here. Only the left motor ramps.

    # Setup outputs
    GPIO.setup(AIN1, GPIO.OUT)
    GPIO.setup(AIN2, GPIO.OUT)
    GPIO.setup(APWM, GPIO.OUT)
    GPIO.setup(BIN1, GPIO.OUT)
    GPIO.setup(BIN2, GPIO.OUT)

    # Initialize PWM at 1 kHz
    pwmA = GPIO.PWM(APWM, 1000)
    pwmA.start(0)

    GPIO._initialized = True


# -----------------------------------------------------
# Motor Control State Machine
# -----------------------------------------------------

states = {
    'STOP': 'STOP',
    'FORWARD': 'FORWARD',
    'BACKWARD': 'BACKWARD',
    'LEFT': 'LEFT',
    'RIGHT': 'RIGHT'
}

current_state = states['STOP']
state_lock = threading.RLock()

current_speed = 0          # Duty cycle, 0-100%
RAMP_STEP = 10             # % per step
RAMP_INTERVAL = 0.05       # Seconds per step: full speed in half a second

# The page repeats its command while a button is held. If it goes quiet, the
# connection probably dropped, so stop.
COMMAND_TIMEOUT = 1.0
last_command_time = 0.0

# Direction pin levels: (AIN1, AIN2, BIN1, BIN2)
DIRECTIONS = {
    'STOP':     (GPIO.LOW, GPIO.LOW, GPIO.LOW, GPIO.LOW),
    'FORWARD':  (GPIO.HIGH, GPIO.LOW, GPIO.LOW, GPIO.HIGH),
    'BACKWARD': (GPIO.LOW, GPIO.HIGH, GPIO.HIGH, GPIO.LOW),
    'LEFT':     (GPIO.HIGH, GPIO.LOW, GPIO.HIGH, GPIO.LOW),
    'RIGHT':    (GPIO.LOW, GPIO.HIGH, GPIO.LOW, GPIO.HIGH),
}


# -----------------------------------------------------
# State Machine Logic
# -----------------------------------------------------

def mot_state(new_state):
    """Change direction. Speed restarts from zero and ramp_loop() brings it up."""
    global current_state, current_speed, last_command_time

    with state_lock:
        last_command_time = time.monotonic()
        if current_state == new_state:
            return
        print(f"State change: {current_state} -> {new_state}")
        current_state = new_state
        current_speed = 0
        pwmA.ChangeDutyCycle(0)
        for pin, level in zip((AIN1, AIN2, BIN1, BIN2), DIRECTIONS[new_state]):
            GPIO.output(pin, level)


def ramp_loop():
    """One background thread: ramp up while moving, and stop if commands stop arriving."""
    global current_speed
    while True:
        with state_lock:
            if current_state != 'STOP':
                if time.monotonic() - last_command_time > COMMAND_TIMEOUT:
                    print("No recent command, stopping.")
                    mot_state('STOP')
                elif current_speed < 100:
                    current_speed = min(100, current_speed + RAMP_STEP)
                    pwmA.ChangeDutyCycle(current_speed)
        time.sleep(RAMP_INTERVAL)


def start_background_threads():
    threading.Thread(target=ramp_loop, daemon=True).start()
    threading.Thread(target=Balance.main, daemon=True).start()


# -----------------------------------------------------
# Web Routes
# -----------------------------------------------------
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/move', methods=['POST'])
def move():
    direction = request.json['command']

    if direction == 'forward':
        mot_state('FORWARD')
    elif direction == 'backward':
        mot_state('BACKWARD')
    elif direction == 'left':
        mot_state('LEFT')
    elif direction == 'right':
        mot_state('RIGHT')
    elif direction == 'stop':
        mot_state('STOP')
    else:
        return jsonify({'status': 'error', 'message': 'Invalid command'}), 400

    return jsonify({'status': 'ok', 'command': direction})
# -----------------------------------------------------
# System Control Routes
# -----------------------------------------------------
@app.route('/status')
def status():
    # CPU and system stats
    cpu_temp = None
    try:
        with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
            cpu_temp = round(int(f.read()) / 1000, 1)
    except:
        cpu_temp = "N/A"

    cpu_usage = psutil.cpu_percent(interval=0.5)
    mem = psutil.virtual_memory()
    disk = psutil.disk_usage('/')
    uptime_seconds = time.time() - psutil.boot_time()
    uptime = time.strftime("%Hh %Mm", time.gmtime(uptime_seconds))

    # Network info
    try:
        ip_address = socket.gethostbyname(socket.gethostname())
    except:
        ip_address = "N/A"

    # Check if camera port 8889 open
    cam_status = "Closed"
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(0.5)
    result = sock.connect_ex(("localhost", 8889))
    if result == 0:
        cam_status = "Open"
    sock.close()

    return jsonify({
        "CPU Temp": f"{cpu_temp}°C",
        "CPU Usage": f"{cpu_usage}%",
        "RAM Usage": f"{mem.percent}%",
        "Disk Usage": f"{disk.percent}%",
        "Uptime": uptime,
        "IP Address": ip_address,
        "Camera Port": f"8889 ({cam_status})"
    })


@app.route('/reboot', methods=['POST'])
def reboot_pi():
    os.system("sudo reboot")
    return jsonify({"message": "Rebooting Raspberry Pi..."})


@app.route('/shutdown', methods=['POST'])
def shutdown_pi():
    os.system("sudo shutdown now")
    return jsonify({"message": "Shutting down Raspberry Pi..."})


##CLEANUP

@app.route('/cleanup')
def cleanup():
    mot_state('STOP')
    GPIO.cleanup()
    return "GPIO cleaned up"
#------------------------------------------------------
#Run the gps commands here
#------------------------------------------------------
@app.route('/gps')
def gps_status():
    return jsonify(gps_module.get_data())

@app.route('/ping')
def ping_location():
    data = gps_module.get_data()
    print(f"[PING] Location: {data}")
    return jsonify({"message": "Pinged!", "gps_data": data})

# -----------------------------------------------------
# Run Flask Server
# -----------------------------------------------------
if __name__ == '__main__':
    try:
        start_background_threads()
        app.run(host='0.0.0.0', port=8000, debug=False, use_reloader=False)
    except KeyboardInterrupt:
        pass
    finally:
        mot_state('STOP')
        GPIO.cleanup()
        print("GPIO cleaned up on exit")

