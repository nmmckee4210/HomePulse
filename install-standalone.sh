#!/usr/bin/env bash
# Run on the Mac. Keep stdin attached to the terminal for SSH and sudo.
set -euo pipefail
cd "$(dirname "$0")"
source ./pi-config.sh
if [[ ! -s pi-original.py || ! -s app.py ]]; then
  echo "Expected the original Pi snapshot and updated app.py in the deploy folder." >&2
  exit 1
fi
expected=$(shasum -a 256 pi-original.py | cut -d ' ' -f 1)

ssh -t "$pi_ssh_target" "set -eu
cd /home/$pi_user/homepulse-backend
umask 077
stage=\$(mktemp -d .homepulse-install.XXXXXX)
trap 'rm -f \"\$stage/app.py\"; rmdir \"\$stage\"' EXIT
cat > \"\$stage/app.py\" <<'HOMEPULSE_APP'
$(cat app.py)
HOMEPULSE_APP
venv/bin/python - \"\$stage/app.py\" '$expected' <<'HOMEPULSE_INSTALL'
$(cat install_standalone.py)
HOMEPULSE_INSTALL
"
