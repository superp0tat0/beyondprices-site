#!/bin/bash
# Beyond Prices — serve the built site (docs/) on this Mac so it can be opened from other
# devices on the same network or over VPN. Double-click to start; close the window to stop.
cd "$(dirname "$0")" || exit 1
PORT=8765
INFO="serve-info.txt"
{
  echo "started: $(date)"
  echo "port: $PORT"
  echo "hostname: $(scutil --get LocalHostName 2>/dev/null).local"
  for i in $(ifconfig -l); do
    ip=$(ipconfig getifaddr "$i" 2>/dev/null) && echo "address ($i): http://$ip:$PORT/"
  done
} > "$INFO"
cat "$INFO"
echo
echo "Serving docs/ on port $PORT. Leave this window open. Press Ctrl+C or close it to stop."
python3 -m http.server "$PORT" --bind 0.0.0.0 --directory docs 2>&1 | tee -a serve-log.txt
echo "server exited: $(date)" >> "$INFO"
