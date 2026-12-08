#!/bin/bash
# Beyond Prices — build the site and serve it from this Mac, so it can be opened from other
# devices on the same network or over VPN. Double-click to start; close the window to stop.
cd "$(dirname "$0")" || exit 1
PORT=8765
python3 build.py || { echo "Build failed. If libraries are missing: pip3 install -r requirements.txt"; read -r; exit 1; }
for i in $(ifconfig -l); do
  ip=$(ipconfig getifaddr "$i" 2>/dev/null) && echo "http://$ip:$PORT/"
done
echo "Serving on port $PORT. Leave this window open. Press Ctrl+C or close it to stop."
python3 -m http.server "$PORT" --bind 0.0.0.0 --directory docs
