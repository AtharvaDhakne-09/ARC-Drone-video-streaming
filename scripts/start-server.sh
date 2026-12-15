#!/bin/bash
cd ~/drone-stream
source venv/bin/activate
sudo pkill -9 mediamtx 2>/dev/null || true
./mediamtx mediamtx.yml
