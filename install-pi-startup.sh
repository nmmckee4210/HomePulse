#!/usr/bin/env bash
# Run from a Mac Terminal. SSH and sudo prompt for credentials on the terminal.
set -euo pipefail
cd "$(dirname "$0")"
source ./pi-config.sh

# Pass the unit in the remote command so that SSH can keep stdin for sudo.
unit=$(sed "s/@PI_USER@/$pi_user/g" homepulse.service.in)
ssh -t "$pi_ssh_target" "
set -eu
cd /home/$pi_user/homepulse-backend
if [ ! -f app.py ] || [ ! -x venv/bin/python ]; then
  echo 'Expected app.py and venv/bin/python in the Home Pulse backend directory.' >&2
  exit 1
fi

target=/etc/systemd/system/homepulse.service
tmpdir=\$(mktemp -d)
trap 'rm -f \"\$tmpdir/homepulse.service\"; rmdir \"\$tmpdir\"' EXIT
cat > \"\$tmpdir/homepulse.service\" <<'UNIT'
${unit}
UNIT
if [ -e \"\$target\" ] || [ -L \"\$target\" ]; then
  if ! cmp -s \"\$tmpdir/homepulse.service\" \"\$target\"; then
    echo 'An existing homepulse.service differs. No changes made.' >&2
    exit 1
  fi
elif systemctl cat homepulse.service >/dev/null 2>&1; then
  echo 'Home Pulse already has a service in another directory. No changes made.' >&2
  exit 1
fi

if ! systemctl is-active --quiet homepulse.service && ss -H -ltn 'sport = :5000' | grep -q .; then
  echo 'Port 5000 is busy. Stop the manually started Flask server with Control+C in its Terminal, then rerun this installer.' >&2
  exit 1
fi

systemd-analyze verify \"\$tmpdir/homepulse.service\"
sudo install -o root -g root -m 0644 \"\$tmpdir/homepulse.service\" \"\$target\"
sudo systemctl daemon-reload
sudo systemctl enable --now homepulse.service
systemctl is-enabled homepulse.service

for attempt in {1..15}; do
  if systemctl is-active --quiet homepulse.service &&
     curl -fs --max-time 2 http://127.0.0.1:5000/api/thermostat; then
    echo
    echo 'Home Pulse is active and enabled at boot. You can close this Terminal.'
    exit 0
  fi
  sleep 1
done
echo 'The API did not respond. Check the service log below.' >&2
sudo journalctl -u homepulse.service -n 25 --no-pager
exit 1
"
