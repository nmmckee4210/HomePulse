"""Home Pulse sensor and automatic thermostat API for the Raspberry Pi."""

import json
import math
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock, Thread
import time

from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)
SETTINGS_FILE = Path(__file__).with_name("homepulse-settings.json")
lock = Lock()


def valid_setpoint(value):
    return type(value) in (int, float) and 50 <= value <= 90


def load_setpoint():
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return 72
    if not isinstance(data, dict) or not valid_setpoint(data.get("setpoint")):
        raise ValueError(f"Invalid set point in {SETTINGS_FILE}")
    return data["setpoint"]


def save_setpoint(value):
    # Replace the file only after the new target is safely written.
    tmp = NamedTemporaryFile(mode="w", dir=SETTINGS_FILE.parent, encoding="utf-8", delete=False)
    try:
        with tmp:
            json.dump({"setpoint": value}, tmp)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp.name, SETTINGS_FILE)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


thermostat = {
    "temperature": None,
    "humidity": None,
    "setpoint": load_setpoint(),
    "controller": "pi",
    "mode": "off",
    "status": "starting",
}


def update_status():
    """Called under the lock after each sensor sample or target change."""
    actual = thermostat["temperature"]
    target = thermostat["setpoint"]
    if actual is None:
        mode, status = "off", "sensor_error"
    elif actual < target:
        mode, status = "heat", "heating"
    elif actual > target:
        mode, status = "cool", "cooling"
    else:
        mode, status = "off", "idle"
    thermostat.update(mode=mode, status=status)


def sample_sensor(sensor):
    try:
        temperature = round(sensor.temperature * 9 / 5 + 32, 1)
        humidity = round(sensor.relative_humidity, 1)
        if not math.isfinite(temperature) or not math.isfinite(humidity):
            raise ValueError("Non-finite sensor reading")
    except Exception as error:
        app.logger.warning("Sensor error: %s", error)
        temperature = humidity = None
    with lock:
        thermostat.update(temperature=temperature, humidity=humidity)
        update_status()


def read_sensor(sensor):
    while True:
        sample_sensor(sensor)
        time.sleep(2)


@app.get("/")
def home():
    return jsonify({"message": "HomePulse.js is online"})


@app.get("/api/thermostat")
def get_thermostat():
    with lock:
        return jsonify(thermostat)


@app.post("/api/mode")
def change_mode():
    # Old dashboard tabs may still send requests. Never override the sensor loop.
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or data.get("mode") not in ("off", "heat", "cool"):
        return jsonify(error="Invalid mode"), 400
    with lock:
        if data["mode"] != thermostat["mode"]:
            return jsonify(error="The Raspberry Pi selects the mode automatically."), 409
        return jsonify(thermostat)


@app.post("/api/setpoint")
def change_setpoint():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not valid_setpoint(data.get("setpoint")):
        return jsonify(error="Set point must be a number from 50 to 90°F."), 400
    value = data["setpoint"]
    with lock:
        if value != thermostat["setpoint"]:
            try:
                save_setpoint(value)
            except OSError:
                app.logger.exception("Set point write failed")
                return jsonify(error="The Pi could not save the set point to disk."), 500
            thermostat["setpoint"] = value
            update_status()
        return jsonify(thermostat)


if __name__ == "__main__":
    import board
    import adafruit_ahtx0

    sensor = adafruit_ahtx0.AHTx0(board.I2C())
    Thread(target=read_sensor, args=(sensor,), daemon=True).start()
    app.run(host="0.0.0.0", port=5000, debug=False)
