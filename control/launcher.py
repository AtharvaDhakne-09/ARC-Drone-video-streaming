import json, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8-sig"))

def find_camera(ffmpeg):
    """Discover the first dshow video device name."""
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-list_devices", "true", "-f", "dshow", "-i", "dummy"],
        capture_output=True, text=True, errors="ignore"
    )
    match = re.search(r'"(.+?)"\s*\(video\)', proc.stderr)
    if not match:
        sys.exit("No camera found. Check USB/webcam connection.")
    return match.group(1)

def build_ffmpeg_cmd(camera, cfg):
    v = cfg["video"]
    url = f'rtsp://{cfg["server_ip"]}:{cfg["rtsp_port"]}/{cfg["path"]}'
    return [
        cfg["ffmpeg_path"], "-hide_banner", "-loglevel", "info",
        "-f", "dshow", "-rtbufsize", "256M",
        "-video_size", v["size"], "-framerate", str(v["fps"]),
        "-vcodec", "mjpeg", "-i", f"video={camera}",
        "-an", "-c:v", "libx264",
        "-preset", "ultrafast", "-tune", "zerolatency",
        "-profile:v", "baseline", "-level", "3.0",
        "-pix_fmt", "yuv420p",
        "-g", str(v["fps"]), "-keyint_min", str(v["fps"]), "-sc_threshold", "0",
        "-b:v", v["bitrate"], "-maxrate", v["maxrate"], "-bufsize", v["bufsize"],
        "-f", "rtsp", "-rtsp_transport", "tcp", url
    ]

def start_tunnel(cfg):
    return subprocess.Popen([
        "ssh", "-i", cfg["ssh_key"], "-N",
        "-o", "ExitOnForwardFailure=yes",
        "-L", f'{cfg["local_tunnel_port"]}:127.0.0.1:{cfg["rtsp_port"]}',
        f'{cfg["ssh_user"]}@{cfg["server_ip"]}'
    ])

def main():
    cam = find_camera(CFG["ffmpeg_path"])
    print(f"[+] Camera detected: {cam}")

    print("[+] Starting SSH tunnel...")
    tunnel = start_tunnel(CFG)
    time.sleep(2)

    cmd = build_ffmpeg_cmd(cam, CFG)
    print("[+] Launching FFmpeg publisher...")
    ff = subprocess.Popen(cmd)

    print("\n=== STREAM IS LIVE ===")
    print(f"Browser (WebRTC): http://{CFG['server_ip']}:{CFG['webrtc_port']}/{CFG['path']}/")
    print(f"Secure RTSP     : rtsp://127.0.0.1:{CFG['local_tunnel_port']}/{CFG['path']}")
    print("Press Ctrl+C to stop.\n")

    try:
        ff.wait()
    except KeyboardInterrupt:
        print("\nStopping...")
        ff.terminate()
        tunnel.terminate()

if __name__ == "__main__":
    main()