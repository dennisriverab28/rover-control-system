<p align="center">
  <img src="docs/banner.svg" alt="Live-Video Rover Driven From a Web Browser" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Raspberry_Pi-A22846?logo=raspberrypi&logoColor=white" alt="Raspberry Pi">
  <img src="https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white" alt="Flask">
  <img src="https://img.shields.io/badge/MPU--6050-0AA" alt="MPU-6050">
  <img src="https://img.shields.io/badge/status-complete-22c55e" alt="Status">
</p>

<p align="center">
  A Raspberry Pi rover you drive from a web page, with live low-latency video, GPS and a
  self-leveling camera. Any device on the same network can control it.
</p>

<p align="center">
  <i>Digital Communications Lab, Texas Tech University · Dennis Rivera · Quinton Cook · Kohen Yoakum · Aidan La Gaurdia</i>
</p>

---

## What it does

- **Live video:** the camera streams 640x480 video, set to 30 fps. GStreamer encodes it for low latency and
  MediaMTX serves it to the browser. It runs separately from the controls, so neither slows the other down.
- **Browser control:** hold the on-screen arrows or your keyboard's arrow keys to drive. Let go to stop.
- **Lost-connection stop:** the page repeats its command while you hold a button. If those stop for one second, so does the rover.
- **Camera leveling:** an MPU-6050 motion sensor and a small motor offset the rover's natural tilt. It blends gyro and
  accelerometer readings, then feeds a PID loop.
- **GPS:** a background thread reads position, altitude and satellite count.
- **System panel:** CPU temperature, memory, uptime and camera status, plus reboot and shutdown.

```mermaid
flowchart LR
    CAM[Camera] --> GST[GStreamer] --> MTX[MediaMTX] -->|video| UI[Web page]
    UI -->|drive commands| APP[rover_app.py]
    APP --> DRV[Motor driver] --> MOT[Drive motors]
    IMU[MPU-6050] --> BAL[Balance.py] --> LVL[Leveling motor]
    GPS[GPS] --> APP
    APP -->|GPS and status| UI
```

## Status

The version we demonstrated is `rover_app.py`, originally named `fixed_threading.py`. For a while this repo pointed at an
unfinished file instead, which is now in `archive/`.

In December 2026 the code was reviewed again. The lost-connection stop and automatic
start of the leveling loop were added, and a bug that could leave the rover stuck after a quick stop and start was fixed.
**These changes are tested with simulated hardware, not on the rover.**

**Known limits**

- Only the left motor's speed ramps. The right motor's speed isn't controlled in software, because the leveling motor uses that pin.
- Speed ramps up over half a second, but stops are immediate.
- There is no login. Anyone on the network can drive it, reboot it or shut it down.

## Wiring (BCM pins)

| Part | Pins |
|---|---|
| Left motor | 23, 24, PWM 12 |
| Right motor | 27, 17 |
| Leveling motor | 5, 6, PWM 13 |
| MPU-6050 | I2C |
| GPS | UART (`/dev/ttyAMA0`) |

## Run it

Install [MediaMTX](https://github.com/bluenviron/mediamtx) as `~/mediamtx` (or set `MEDIAMTX_BIN`) and GStreamer, then:

```bash
pip install -r requirements.txt
bash start_rover.sh      # video server, then camera, stream and controls, checking each one
```

Open `http://<pi-address>:8000`. Use `check_rover.sh`, `restart_rover.sh` and `stop_rover.sh` to manage it.

## Team

| Who | What |
|---|---|
| **Dennis Rivera** | Video pipeline and camera setup, web page and controls, GPS, threading, motor control, some wiring |
| **Quinton Cook** | Drive controls, speed ramping and motion sensor, together with Dennis |
| **Kohen Yoakum** | Wiring, physical layout, light bar and design help |
| **Aidan La Gaurdia** | Power system and system diagrams |
