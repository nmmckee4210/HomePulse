export function getTargetMode(temperature, setPoint) {
  if (!Number.isFinite(temperature) || !Number.isFinite(setPoint)) return null;
  if (temperature < setPoint) return "heat";
  if (temperature > setPoint) return "cool";
  return "off";
}
