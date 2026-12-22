import { useEffect, useState } from "react";
import ReadingCard from "./components/ReadingCard";
import {
  changeSetPoint,
  refreshThermostat,
  MAX_SET_POINT,
  MIN_SET_POINT,
} from "./services/thermostatApi";
import { getTargetMode } from "./thermostatMode";
import "./App.css";

const modeLabels = { heat: "Heating", cool: "Cooling", off: "Off" };

function describeSaveError(error) {
  if (error.name === "TimeoutError") return "The thermostat didn’t respond within 10 seconds.";
  if (error instanceof SyntaxError) return "The API returned an empty or invalid save response.";
  if (error instanceof TypeError) return "The connection to the thermostat API failed.";
  return error.message;
}

function App() {
  const [thermostat, setThermostat] = useState(null);
  const [offline, setOffline] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState(null);
  const [modeError, setModeError] = useState(null);

  useEffect(() => {
    // Cancel any older reading during a write, then fetch the latest state.
    if (saving) return;
    const controller = new AbortController();
    let timer;

    async function refresh() {
      let delay = 30000;
      try {
        const { thermostat: data, modeError } = await refreshThermostat(controller.signal);
        if (controller.signal.aborted) return;
        setThermostat(data);
        setModeError(modeError ? describeSaveError(modeError) : null);
        if (!modeError) delay = 3000;
        // A write can succeed even if its response was lost.
        setSaveError((error) => error?.requested === data.setPoint ? null : error);
        setOffline(false);
      } catch {
        if (controller.signal.aborted) return;
        setOffline(true);
      }
      timer = setTimeout(refresh, delay);
    }

    refresh();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [saving]);

  const setPoint = thermostat?.setPoint;
  const canAdjust = !offline && !saving && setPoint != null;
  const targetMode = getTargetMode(thermostat?.temperature, setPoint);
  const mode = thermostat?.mode;
  const modeLabel = mode === "off" && targetMode === "off" ? "Idle" : modeLabels[mode];

  async function adjustSetPoint(step) {
    if (!canAdjust) return;
    const next = Math.min(MAX_SET_POINT, Math.max(MIN_SET_POINT, setPoint + step));
    setSaveError(null);
    setSaving(true);
    try {
      setThermostat(await changeSetPoint(next));
    } catch (error) {
      setSaveError({ requested: next, reason: describeSaveError(error) });
    } finally {
      setSaving(false);
    }
  }

  let status = thermostat ? "Connected" : "Connecting…";
  if (offline) status = thermostat ? "Offline · Last known readings" : "Offline · Retrying";

  return (
    <main className="dashboard">
      <header className="dashboard-header">
        <div>
          <h1>Home Pulse</h1>
          <p>Smart Home Monitoring</p>
        </div>
        <span className={offline ? "status offline" : "status"} role="status">
          {status}
        </span>
      </header>

      <section className="readings-grid">
        <ReadingCard title="Temperature" value={thermostat?.temperature} unit="°F" />
        <ReadingCard title="Humidity" value={thermostat?.humidity} unit="%" />
        <ReadingCard title="Pressure" value={thermostat?.pressure} unit="hPa" />
      </section>

      <section className="controls">
        <div className="control set-point">
          <div>
            <label htmlFor="setPoint">Set Point</label>
            <p className="set-point-hint" aria-live="polite">
              {saving ? "Saving…" : `${MIN_SET_POINT}–${MAX_SET_POINT}°F`}
            </p>
          </div>
          <div className="stepper">
            <button
              type="button"
              aria-label="Decrease set point by 1°F"
              disabled={!canAdjust || setPoint <= MIN_SET_POINT}
              onClick={() => adjustSetPoint(-1)}
            >
              −
            </button>
            <output id="setPoint" aria-busy={saving}>
              {setPoint ?? "—"}{setPoint != null && <span className="unit">°F</span>}
            </output>
            <button
              type="button"
              aria-label="Increase set point by 1°F"
              disabled={!canAdjust || setPoint >= MAX_SET_POINT}
              onClick={() => adjustSetPoint(1)}
            >
              +
            </button>
          </div>
          {saveError && (
            <p className="save-error" role="alert">
              Couldn’t confirm {saveError.requested}°F. {saveError.reason}
            </p>
          )}
        </div>
        <div className="control mode-card">
          <label htmlFor="mode">Thermostat Mode</label>
          <output id="mode" data-mode={mode}>
            {offline || !targetMode ? "—" : modeLabel ?? "—"}
          </output>
          {offline || !targetMode ? (
            <p className="mode-hint">Waiting for readings</p>
          ) : thermostat?.controller === "pi" ? (
            <p className="mode-hint">Automatic · Raspberry Pi</p>
          ) : modeError ? (
            <p className="save-error" role="alert">
              Couldn’t switch to {modeLabels[targetMode]}. {modeError}
            </p>
          ) : (
            <p className="mode-hint">{mode === targetMode ? "Automatic" : "Switching…"}</p>
          )}
        </div>
      </section>
    </main>
  );
}

export default App;
