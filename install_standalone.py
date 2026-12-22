"""Install the checked Home Pulse upgrade on the Pi as the service user."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.request import urlopen


APP = Path("app.py")
SETTINGS = Path("homepulse-settings.json")
SERVICE = "homepulse.service"


def read_state():
    with urlopen("http://127.0.0.1:5000/api/thermostat", timeout=3) as response:
        return json.load(response)


def restart():
    subprocess.run(["sudo", "systemctl", "restart", SERVICE], check=True)


def verify():
    for _ in range(20):
        try:
            state = read_state()
            actual = state.get("temperature")
            target = state.get("setpoint")
            if state.get("controller") == "pi" and actual is not None and target is not None:
                expected = "heat" if actual < target else "cool" if actual > target else "off"
                if state.get("mode") == expected:
                    print(f"Pi control active. Room {actual}°F, target {target}°F, mode {expected}.")
                    return
        except (OSError, ValueError):
            pass  # Flask or the first sensor sample may still be starting.
        time.sleep(1)
    raise RuntimeError("No valid standalone sensor reading after restart.")


def install(candidate, expected_hash):
    for command in ("is-enabled", "is-active"):
        if subprocess.run(["systemctl", command, "--quiet", SERVICE]).returncode:
            raise SystemExit("First enable and start homepulse.service using install-pi-startup.sh.")

    original = APP.read_bytes()
    updated = candidate.read_bytes()
    if original == updated:
        verify()
        return
    if APP.is_symlink() or hashlib.sha256(original).hexdigest() != expected_hash:
        raise SystemExit("The Pi's app.py differs from the reviewed copy. Nothing was replaced.")
    compile(updated, str(APP), "exec")
    subprocess.run(["sudo", "-v"], check=True)
    target = read_state()["setpoint"]
    if type(target) not in (float, int) or not 50 <= target <= 90:
        raise SystemExit("Cannot preserve the current set point. Nothing was replaced.")
    if SETTINGS.exists():
        raise SystemExit("A settings file already exists. Check it before upgrading.")

    backup = Path(f"app.py.before-standalone-{time.time_ns()}")
    shutil.copy2(APP, backup)
    print(f"Original saved as {backup}", flush=True)
    shutil.copymode(APP, candidate)
    with SETTINGS.open("x", encoding="utf-8") as stream:
        json.dump({"setpoint": target}, stream)

    try:
        candidate.replace(APP)
        restart()
        verify()
    except (Exception, KeyboardInterrupt):
        print("Upgrade failed. Restoring the original backend.", file=sys.stderr)
        shutil.copy2(backup, candidate)
        candidate.replace(APP)
        SETTINGS.rename(backup.with_name(backup.name + ".settings.json"))
        restart()
        raise


if __name__ == "__main__":
    install(Path(sys.argv[1]), sys.argv[2])
