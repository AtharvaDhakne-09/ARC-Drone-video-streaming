
# Drone Live Video Streaming Pipeline (v1: Laptop Webcam)

Low-latency live video streaming built for a drone project. Version 1 captures a Windows laptop webcam, encodes to H.264 via FFmpeg, and publishes RTSP/TCP to an AWS EC2 MediaMTX server.

## Live URLs
- WebRTC (Browser): http://13.127.106.202:8889/drone/
- RTSP: rtsp://13.127.106.202:8554/drone
- Local Tunnel RTSP: rtsp://127.0.0.1:18554/drone

## Quick Start
1. Start MediaMTX on AWS:
   ssh -i "path/to/key.pem" ubuntu@13.127.106.202
   cd ~/drone-stream && source venv/bin/activate && ./mediamtx mediamtx.yml

2. Start launcher on Windows:
   python control\launcher.py

3. Open browser: http://13.127.106.202:8889/drone/



