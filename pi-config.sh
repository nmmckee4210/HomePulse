# Both installers source this from the deploy directory. Read only the SSH
# destination, without running the contents of .env.local as shell code.
pi_ssh_target=""
if [[ -f ../.env.local ]]; then
  pi_ssh_target=$(sed -n 's/^PI_SSH_TARGET=//p' ../.env.local | tr -d '\r')
fi

# The username also goes into a remote shell command and a systemd unit.
if [[ ! $pi_ssh_target =~ ^([a-zA-Z_][a-zA-Z0-9_-]*)@[a-zA-Z0-9][a-zA-Z0-9.-]*$ ]]; then
  echo 'Set PI_SSH_TARGET=youruser@your-host in .env.local. See .env.example.' >&2
  exit 1
fi
pi_user=${BASH_REMATCH[1]}
