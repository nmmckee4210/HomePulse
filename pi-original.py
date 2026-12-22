from threading import Thread, Lock
from flask import Flask, jsonify, request
from flask_cors import CORS
import time
import board
import adafruit_ahtx0

app = Flask(__name__)
sensor = adafruit_ahtx0.AHTx0(board.I2C())
CORS(app)

@app.route("/")
def home():
    return jsonify({"message": "HomePulse.js is online"})

#Current thermostat information
###
###
thermostat = {
    "temperature": 70,
    "humidity": "none",
    "setpoint": 72,
    "mode": "off",
    "status": "starting"
}
lock = Lock()



#Determain whether heating or cooling is needed
def update_status():
    temperature = thermostat["temperature"]
    setpoint = thermostat["setpoint"]
    mode = thermostat["mode"]

    if temperature is None:
        thermostat["status"] = "sensor_error"
    elif mode == "heat" and temperature < setpoint:
        thermostat["status"] = "heating"
    elif mode == "cool" and temperature > setpoint:
        thermostat["status"] = "cooling"
    elif mode == "off":
        thermostat["status"] = "off"
    else:
        thermostat["status"] = "idle"

#Continuously read the physical sensor
def read_sensor():
    while True:
        try:
            temperature = sensor.temperature
            humidity = sensor.relative_humidity
            with lock:
                thermostat["temperature"] = round(sensor.temperature * 9 / 5 + 32, 1)
                thermostat["humidity"] = round(humidity, 1)
                update_status()
        except Exception as error:
            print("Sensor error: ", error)
            with lock:
                thermostat["temperature"] = None
                thermostat["humidity"] = None
                update_status()
        time.sleep(2)

#Return thermostat information
@app.route("/api/thermostat", methods=["GET"])
def get_thermostat():
    with lock:
        return jsonify(thermostat)

#Change thermostat mode
@app.route("/api/mode", methods=["POST"])
def change_mode():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON"}), 400
    mode = data.get("mode")
    if mode not in ["off", "heat", "cool"]:
       return jsonify({"error": "Invalid mode"}), 400
    with lock:
       thermostat["mode"] = mode
       update_status()
       return jsonify(thermostat)

#Change thermostat setpoint
@app.route("/api/setpoint", methods=["POST"])
def change_setpoint():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON"}), 400
    setpoint = data.get("setpoint")
    if type(setpoint) not in (int, float):
        return jsonify({"error": "Invalid temperature"}), 400
    if not 50 <= setpoint <= 90:
        return jsonify({"error": "Temperature out of range"}), 400
    with lock:
        thermostat["setpoint"] = setpoint
        update_status()
        return jsonify(thermostat)


#Start the sensor and flask server
if __name__ == "__main__":
    sensor_thread = Thread(target=read_sensor, daemon=True)
    sensor_thread.start()
    app.run(host="0.0.0.0", port=5000, debug=False)
