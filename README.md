# Drone Live Video Streaming Pipeline

**Version:** V1 — Laptop Webcam  
**Purpose:** Low-latency live video transport from a Windows laptop webcam to an AWS EC2 server, with browser playback through WebRTC and RTSP access for compatible clients.

---

## 1. Project Overview

This project creates a live video-streaming pipeline for a drone-related application. In the current V1 implementation, the video source is a **Windows laptop webcam** (or a compatible webcam exposed through Windows DirectShow), rather than a camera mounted on a flying drone.

The Windows machine captures the webcam feed, FFmpeg encodes the video as H.264, and FFmpeg publishes it to a MediaMTX media server running on an AWS EC2 Linux instance. MediaMTX makes the stream available to viewers, including browsers using WebRTC.

An SSH local port-forward is also started by the Windows launcher. It provides a local RTSP route through the SSH connection for RTSP clients. The FFmpeg publisher in the current code publishes directly to the EC2 server's RTSP address; it does **not** publish through that local tunnel.

### What this version does

- Detects an available Windows webcam using FFmpeg's DirectShow device listing.
- Captures video at the configured resolution and frame rate.
- Encodes the captured video into H.264 using low-latency encoder settings.
- Publishes the encoded stream to MediaMTX over RTSP using TCP.
- Starts an SSH local port-forward for local RTSP access.
- Makes the stream available for browser viewing through MediaMTX's WebRTC endpoint.

### What this version does not implement

- Direct connection to a physical drone or drone flight controller.
- Drone telemetry, GPS, altitude, or flight-control commands.
- AI object detection, tracking, or computer vision.
- Audio streaming (the FFmpeg command explicitly disables audio).
- A custom frontend or web dashboard.
- Application-managed recording or video storage.

These can be considered future extensions; they are not features of the current source code.

---

## 2. System Architecture

```text
                 WINDOWS LAPTOP
       +--------------------------------+
       |                                |
       |  Laptop / USB Webcam           |
       |          |                     |
       |          v                     |
       |  Python launcher.py            |
       |  - Reads config.json           |
       |  - Finds camera with FFmpeg    |
       |  - Starts SSH tunnel           |
       |  - Starts FFmpeg publisher     |
       |          |                     |
       |          v                     |
       |  FFmpeg                        |
       |  - DirectShow capture          |
       |  - H.264 encoding              |
       |  - RTSP over TCP               |
       +----------|---------------------+
                  |
                  | Internet
                  | RTSP publish (TCP)
                  v
       +--------------------------------+
       |          AWS EC2               |
       |                                |
       |  MediaMTX media server         |
       |  - Receives RTSP publisher     |
       |  - Hosts stream path: /drone   |
       |  - Provides WebRTC playback    |
       |  - Provides RTSP access        |
       +----------|---------------------+
                  |
          +-------+--------+
          |                |
          v                v
    Web browser       RTSP client
    WebRTC playback   (VLC, etc.)

       SSH local port-forward:
       Windows 127.0.0.1:18554
                 |
                 | SSH encrypted connection
                 v
       EC2 127.0.0.1:8554
       (RTSP server port)
```

### Main components

| Component | Role |
|---|---|
| Webcam | Supplies the live video frames. |
| Python | Coordinates camera discovery, SSH tunneling, and FFmpeg startup. |
| FFmpeg | Captures, encodes, and publishes the video stream. |
| H.264 | Video compression format used by the publisher. |
| RTSP | Streaming protocol used to publish the stream to MediaMTX. |
| TCP | Transport selected for the RTSP publishing connection. |
| AWS EC2 | Hosts the remote Linux streaming server. |
| MediaMTX | Receives and distributes the live media stream. |
| WebRTC | Enables low-latency playback in a compatible browser. |
| SSH | Provides an encrypted connection and local port forwarding. |

---

## 3. Technologies Used

### Python
Python runs the launcher script and coordinates the different processes. It reads the JSON configuration, discovers the camera, builds the FFmpeg command, starts the SSH tunnel, and handles shutdown when the user presses `Ctrl+C`.

### FFmpeg
FFmpeg is the media-processing tool used to capture and encode the webcam video. The current command:
1. Captures the webcam through Windows DirectShow (`dshow`).
2. Reads MJPEG input from the camera.
3. Encodes video using the `libx264` H.264 encoder.
4. Applies low-latency encoding options.
5. Publishes the output to the MediaMTX RTSP endpoint using TCP.

### MediaMTX
MediaMTX is the media server running on the EC2 instance. It receives the publisher's RTSP stream on the `drone` path and provides supported output protocols, including WebRTC and RTSP.

### RTSP — Real Time Streaming Protocol
RTSP is used by FFmpeg to publish the live video to the server. The configured publishing address follows this pattern:

```text
rtsp://<SERVER_IP>:8554/drone
```

### WebRTC — Web Real-Time Communication
WebRTC is used for browser playback. The configured browser URL follows this pattern:

```text
http://<SERVER_IP>:8889/drone/
```

The current README's browser URL uses HTTP. A production deployment should use a properly configured HTTPS/WSS setup where required by the browser and deployment environment.

### SSH — Secure Shell
SSH securely connects the Windows machine to the EC2 Linux server. The launcher creates a local port-forward:

```text
127.0.0.1:18554  ->  EC2 127.0.0.1:8554
```

This lets an RTSP client on the Windows machine connect to the server's RTSP port through the SSH tunnel.

### AWS EC2
AWS EC2 provides the remote Linux machine on which MediaMTX runs. The server must be reachable from the publisher and viewers, and its security group/firewall must allow the required traffic.

---

## 4. End-to-End Workflow

### Step 1 — Read configuration

`control/launcher.py` loads `control/config.json`. This file supplies the server address, ports, stream path, FFmpeg executable path, SSH key path, SSH username, local tunnel port, and video encoding settings.

### Step 2 — Discover the webcam

The Python launcher runs FFmpeg with:

```text
-list_devices true -f dshow -i dummy
```

FFmpeg lists the DirectShow devices available on Windows. The Python code searches the command output for the first device identified as a video device. If no camera is found, the launcher exits with an error message.

### Step 3 — Start the SSH tunnel

The launcher starts SSH with local port forwarding:

```text
-L <LOCAL_PORT>:127.0.0.1:<SERVER_RTSP_PORT>
```

With the current configuration, the local RTSP port is `18554` and the server-side RTSP port is `8554`.

The SSH process is kept running while the stream is active. The launcher waits briefly after starting it before launching FFmpeg.

### Step 4 — Capture webcam frames

FFmpeg uses the Windows DirectShow input interface (`dshow`) to read the selected camera. The configured capture size is `640x360`, at `30` frames per second. The input is declared as MJPEG.

### Step 5 — Encode the video

FFmpeg encodes the camera feed using `libx264`, which produces H.264 video.

The command uses settings intended to reduce encoding delay:

- `ultrafast` preset: prioritizes encoding speed over compression efficiency.
- `zerolatency` tune: disables encoder behavior that can add delay.
- `baseline` profile: uses a broadly compatible H.264 profile.
- `yuv420p`: selects a widely supported pixel format.
- GOP/keyframe interval based on the configured frame rate: at 30 FPS, the configured interval is 30 frames, approximately one second.

The bitrate settings are configured in `config.json`.

### Step 6 — Publish to MediaMTX

FFmpeg publishes the encoded video to:

```text
rtsp://<SERVER_IP>:<RTSP_PORT>/<STREAM_PATH>
```

The current configuration uses the `drone` stream path and RTSP over TCP.

### Step 7 — MediaMTX receives and serves the stream

MediaMTX runs on the EC2 instance. The stream is published to the `drone` path. A viewer can then request the stream through a supported MediaMTX output, such as WebRTC or RTSP.

### Step 8 — View the stream

Open the configured WebRTC URL in a compatible browser. Alternatively, connect an RTSP-compatible player to the local tunneled RTSP URL while the SSH tunnel is running.

### Step 9 — Stop the stream

Press `Ctrl+C` in the Windows launcher terminal. The Python code terminates the FFmpeg process and the SSH tunnel process.

---

## 5. Repository Structure

```text
drone-stream/
├── control/
│   ├── config.json
│   └── launcher.py
├── scripts/
│   ├── ssh-tunnel.ps1
│   └── start-server.sh
├── mediamtx.yml
├── .gitignore
└── README.md
```

### `control/launcher.py`

The main Windows-side launcher.

Responsibilities:
- Loads `config.json`.
- Finds the first available DirectShow video device.
- Builds the FFmpeg capture/encoding/publishing command.
- Starts the SSH local port-forward.
- Starts FFmpeg.
- Prints the stream URLs.
- Stops FFmpeg and SSH when interrupted with `Ctrl+C`.

### `control/config.json`

Central configuration file for the Windows publisher.

| Key | Purpose | Current example |
|---|---|---|
| `server_ip` | Public/reachable address of EC2 | Set this to your EC2 address |
| `rtsp_port` | MediaMTX RTSP port | `8554` |
| `webrtc_port` | MediaMTX WebRTC HTTP port | `8889` |
| `path` | MediaMTX stream path | `drone` |
| `ffmpeg_path` | Full path to FFmpeg executable | Windows-specific |
| `ssh_key` | Path to EC2 SSH private key | Windows-specific `.pem` path |
| `ssh_user` | EC2 SSH username | `ubuntu` |
| `local_tunnel_port` | Local port opened by SSH | `18554` |
| `video.size` | Webcam capture resolution | `640x360` |
| `video.fps` | Capture frame rate | `30` |
| `video.bitrate` | Target video bitrate | `800k` |
| `video.maxrate` | Maximum video rate | `1000k` |
| `video.bufsize` | Rate-control buffer size | `200k` |

Update machine-specific paths and server details before running the project on another computer.

### `mediamtx.yml`

MediaMTX server configuration.

The supplied file configures:
- MoQ over HTTP/2 listener on port `8892`.
- MoQ over HTTP/3/WebTransport listener on port `8892`.
- MoQ over QUIC listener on port `8893`.
- Automatically generated TLS key and certificate names (`auto.key` and `auto.crt`).
- CORS allowed origins as `["*"]`.
- Default path behavior with publisher as the source.
- The `drone` stream path.

The file also contains MediaMTX's extensive default path options, including recording, forwarding, Raspberry Pi camera, hooks, and source settings. Their presence in the configuration template does **not** mean the application currently uses or exposes all those features.

The RTSP and WebRTC ports used by the launcher are MediaMTX's standard ports in this setup. Confirm the effective server configuration and firewall rules if you change the MediaMTX version or configuration.

### `scripts/start-server.sh`

Linux shell script for starting MediaMTX on the EC2 machine.

It:
1. Changes directory to `~/drone-stream`.
2. Activates the Python virtual environment at `venv/`.
3. Attempts to stop existing MediaMTX processes using `sudo pkill -9 mediamtx`.
4. Starts MediaMTX with `mediamtx.yml`.

**Note:** The current script activates a virtual environment even though the MediaMTX executable itself is not a Python package. The script assumes that `venv/` exists. The `sudo pkill -9` command forcefully terminates matching MediaMTX processes, so use it carefully on a shared server.

### `scripts/ssh-tunnel.ps1`

A standalone Windows PowerShell command for creating the same SSH local port-forward used by the Python launcher.

It maps local port `18554` to the EC2 machine's loopback RTSP port `8554`.

The script currently contains a machine-specific private-key path. Update it before use. Do not commit private key files.

### `.gitignore`

Ignores:
- `.pem` and `.key` private-key files.
- Python virtual environments.
- Python bytecode/cache files.
- Log files.

---

## 6. Requirements and Prerequisites

### Windows publisher machine

- Windows 10/11.
- Python 3 installed and available from the terminal.
- FFmpeg installed.
- A working built-in or USB webcam.
- OpenSSH client (`ssh`) available in PATH.
- Network access to the EC2 server.
- Permission to use the EC2 SSH private key.

### AWS EC2 server

- A running Linux EC2 instance.
- MediaMTX executable available in the project directory.
- `mediamtx.yml` available beside the executable.
- SSH access for the configured user.
- Inbound firewall/security-group rules for the streaming protocols and ports actually used.
- Sufficient network bandwidth for the selected video bitrate and number of viewers.

The server-side startup script assumes this directory layout:

```text
~/drone-stream/
├── mediamtx
├── mediamtx.yml
└── venv/
```

The `venv/` directory is only needed because the supplied startup script attempts to activate it.

---

## 7. Installation and Setup

### A. Configure the EC2 server

1. Create or start an Ubuntu EC2 instance.
2. Connect to it using SSH.
3. Place the MediaMTX executable and `mediamtx.yml` in `~/drone-stream/`.
4. Make sure the executable has permission to run:

```bash
chmod +x ~/drone-stream/mediamtx
```

5. Start the server:

```bash
cd ~/drone-stream
./mediamtx mediamtx.yml
```

You can also use the supplied startup script after confirming its assumptions:

```bash
chmod +x scripts/start-server.sh
./scripts/start-server.sh
```

Keep the server process running while publishing and viewing the stream.

### B. Configure the Windows machine

1. Install Python 3.
2. Install FFmpeg and confirm that the executable works.
3. Install or enable the Windows OpenSSH client.
4. Connect your webcam.
5. Edit `control/config.json`.
6. Set `server_ip` to your EC2 public IP or DNS name.
7. Set `ffmpeg_path` to the actual FFmpeg executable location.
8. Set `ssh_key` to the location of your EC2 private key.
9. Confirm that `ssh_user` matches the EC2 image's configured username.
10. Confirm that the local tunnel port is available.

Check the tools from PowerShell:

```powershell
python --version
ssh -V
```

Check FFmpeg:

```powershell
& "C:\path\to\ffmpeg.exe" -version
```

### C. Run the publisher

From the repository root in PowerShell:

```powershell
python control\launcher.py
```

The launcher should:
1. Detect a camera.
2. Start the SSH tunnel.
3. Start the FFmpeg publisher.
4. Print the browser and local RTSP URLs.

Leave the terminal running while streaming.

---

## 8. Accessing the Live Stream

Replace `<SERVER_IP>` with the current EC2 public IP or DNS name.

### Browser playback — WebRTC

```text
http://<SERVER_IP>:8889/drone/
```

Open this address in a compatible browser after the publisher is running and MediaMTX has received the stream.

### RTSP playback through the SSH tunnel

```text
rtsp://127.0.0.1:18554/drone
```

This address is available on the Windows machine while the SSH tunnel is running. It can be opened using an RTSP-compatible player such as VLC.

### Direct server RTSP endpoint

```text
rtsp://<SERVER_IP>:8554/drone
```

This is the publishing endpoint used by FFmpeg in the current launcher. It may also be used by an RTSP reader if the server and network policy permit direct access.

---

## 9. Network Ports

The current configuration and scripts refer to these ports:

| Port | Transport | Purpose |
|---|---|---|
| `22` | TCP | SSH access and port forwarding |
| `8554` | TCP | RTSP publishing/reading |
| `8889` | TCP | MediaMTX WebRTC HTTP endpoint |
| `8892` | TCP | MoQ over HTTP/2 listener in supplied configuration |
| `8892` | UDP | MoQ over HTTP/3/WebTransport listener in supplied configuration |
| `8893` | UDP | MoQ over QUIC listener in supplied configuration |
| `18554` | Local TCP | Windows-side SSH forwarded RTSP port |

Only open ports that are required by your deployment. For a basic version using RTSP publishing, WebRTC browser playback, and SSH tunneling, verify the relevant RTSP, WebRTC, and SSH traffic. The MoQ listeners are configured in the supplied file but are not invoked by the Python launcher.

WebRTC may require additional UDP connectivity for media transport depending on the MediaMTX configuration and network environment. Check the MediaMTX documentation and your actual deployment configuration before finalizing firewall rules. Do not assume that opening only the HTTP WebRTC port is sufficient in every network.

---

## 10. Video Encoding Configuration

The current `config.json` uses:

| Setting | Value | Meaning |
|---|---:|---|
| Resolution | `640x360` | Width 640 pixels, height 360 pixels |
| Frame rate | `30 FPS` | Up to 30 captured frames per second |
| Target bitrate | `800 kbps` | Target encoded video bitrate |
| Maximum rate | `1000 kbps` | Configured maximum rate |
| Buffer size | `200 kbps` | FFmpeg rate-control buffer setting |
| Codec | H.264 | Video compression format |
| Pixel format | `yuv420p` | Commonly supported 4:2:0 pixel format |
| Encoder preset | `ultrafast` | Faster encoding with less compression efficiency |
| Encoder tune | `zerolatency` | Low-delay encoding behavior |
| RTSP transport | TCP | Reliable transport for RTSP publishing |

These are the configured encoder parameters, not a guarantee of actual end-to-end latency or constant bitrate. Actual quality and delay depend on the camera, machine performance, network conditions, server, and viewer.

### Why use low-latency settings?

For live video, a viewer should see frames as soon as possible. Encoder buffering and complex compression can add delay. The `ultrafast` preset and `zerolatency` tune are selected to reduce encoding delay, while the bitrate and resolution settings help control bandwidth usage.

---

## 11. Troubleshooting

### Error: No camera found

Possible causes:
- Webcam is disconnected or disabled.
- Another application is exclusively using the camera.
- FFmpeg cannot access the camera through DirectShow.

Try:
- Reconnect the webcam.
- Check Windows camera permissions.
- Close other camera applications.
- List DirectShow devices manually:

```powershell
& "C:\path\to\ffmpeg.exe" -hide_banner -list_devices true -f dshow -i dummy
```

### Error: FFmpeg executable not found

Check `ffmpeg_path` in `control/config.json`. It must point to the actual FFmpeg executable, usually `ffmpeg.exe`.

### Error: SSH authentication failed

Check:
- `ssh_key` points to the correct private key.
- `ssh_user` is correct for the EC2 image.
- The EC2 security group allows SSH from your network.
- The key is valid and readable.

Test SSH independently:

```powershell
ssh -i "C:\path\to\key.pem" ubuntu@<SERVER_IP>
```

### Error: SSH tunnel cannot bind to local port

Another process may already be using port `18554`. Choose another unused `local_tunnel_port` in `config.json`, or stop the process using that port.

### Error: FFmpeg cannot publish to RTSP

Check:
- MediaMTX is running on EC2.
- The server IP and RTSP port are correct.
- The EC2 firewall/security group permits RTSP TCP traffic from the publisher.
- The stream path matches `drone`.
- No incompatible publisher is already occupying the path.

Read the MediaMTX and FFmpeg terminal output for the exact error.

### Browser page does not show video

Check:
- The publisher is running.
- MediaMTX has received a stream on the `drone` path.
- The URL uses the correct server address and WebRTC port.
- The browser is compatible with the stream and codec.
- Network/firewall rules permit the WebRTC signaling and media traffic required by the deployment.

A reachable WebRTC page does not necessarily mean a publisher is currently sending video.

### Stream is delayed or unstable

Possible causes include:
- Weak Wi-Fi or internet connection.
- High CPU usage during encoding.
- Insufficient upload bandwidth.
- Packet loss or network congestion.
- High capture or encoding latency.

Possible experiments:
- Reduce resolution.
- Reduce frame rate.
- Reduce target bitrate.
- Use a wired network.
- Monitor CPU and network utilization on the publisher and server.

Change one parameter at a time and compare the result.

---

## 12. Security Notes

Before publishing this repository:

- Do not commit `.pem` private keys, `.key` files, passwords, or other secrets.
- Replace machine-specific paths in `config.json` and `ssh-tunnel.ps1` with local configuration values.
- Consider moving machine-specific values into environment variables or a separate untracked configuration file.
- Restrict EC2 security-group rules to trusted source IP addresses wherever practical.
- Avoid exposing RTSP or management endpoints publicly unless necessary.
- The supplied MediaMTX configuration uses `moqAllowOrigins: ["*"]`; restrict allowed origins for a production deployment.
- The supplied configuration uses automatically generated certificate/key names. Review TLS configuration before exposing services publicly.
- The SSH tunnel protects the forwarded RTSP connection between the Windows machine and EC2. The current FFmpeg publishing command, however, sends RTSP directly to the server over TCP rather than through SSH. Do not describe that publisher connection as SSH-encrypted.
- The browser URL shown in this project is HTTP. Use a properly secured HTTPS deployment for production browser access.

---

## 13. Current Limitations

1. The current video source is a laptop/USB webcam, not a drone camera.
2. The launcher selects the first video device matched by its DirectShow output; it does not provide a camera-selection menu.
3. The publisher sends video only; audio is disabled with `-an`.
4. The launcher starts the SSH tunnel and waits for two seconds, but does not perform a full tunnel-readiness or server-health check.
5. The current launcher waits for FFmpeg to exit. It does not automatically restart FFmpeg after a failure.
6. Cleanup is implemented for `Ctrl+C`; unexpected termination may leave child processes running.
7. Configuration contains Windows-specific executable and SSH-key paths that must be changed on another machine.
8. The current publisher uses a direct RTSP/TCP connection to EC2. The SSH tunnel is a separate local RTSP access path.
9. No authentication is configured in the shown `paths` section for stream publishing or reading. Review access control before public deployment.
10. No application-level recording, telemetry, or computer-vision pipeline is implemented.

---

## 14. Possible Future Improvements

- Replace the laptop webcam input with a real drone camera/video source.
- Add camera selection and camera health checks.
- Add automatic reconnection and process supervision.
- Add robust shutdown handling for all child processes.
- Add stream status monitoring and server health checks.
- Add authentication and access control for publishers and viewers.
- Configure HTTPS and secure browser playback.
- Add recording and storage management if required.
- Add a web dashboard for stream status and controls.
- Add drone telemetry such as GPS, altitude, speed, and battery level.
- Integrate computer vision for object detection or tracking.
- Measure end-to-end latency, frame rate, bitrate, and packet loss under different network conditions.

These are proposed extensions, not existing capabilities of V1.

---

## 15. Quick Command Reference

### Start MediaMTX on EC2

```bash
cd ~/drone-stream
./mediamtx mediamtx.yml
```

### Start the Windows publisher

```powershell
python control\launcher.py
```

### Start the SSH tunnel manually

```powershell
ssh -i "C:\path\to\key.pem" -N -L 18554:127.0.0.1:8554 ubuntu@<SERVER_IP>
```

### Open browser playback

```text
http://<SERVER_IP>:8889/drone/
```

### Open RTSP through the local tunnel

```text
rtsp://127.0.0.1:18554/drone
```

### Stop

Press `Ctrl+C` in the launcher terminal.

---

## 16. Project Summary

The project demonstrates a basic low-latency live video pipeline using Python, FFmpeg, RTSP, MediaMTX, WebRTC, SSH, and AWS EC2.

The Windows-side Python launcher automates camera discovery and process startup. FFmpeg captures and H.264-encodes the webcam feed, then publishes it to the MediaMTX server over RTSP/TCP. MediaMTX distributes the stream so that a compatible browser can view it through WebRTC. An SSH local port-forward separately provides a local RTSP access route.

**In simple terms:** the webcam captures the video, FFmpeg prepares and sends it, MediaMTX receives and distributes it, and the browser displays it live. 
