/** Ultra's "offline - 5m ago": seconds, minutes or hours since, rounded. */
export function ago(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds));
  if (whole < 60) {
    return `${whole}s ago`;
  }
  if (whole < 3600) {
    return `${Math.round(whole / 60)}m ago`;
  }
  return `${Math.round(whole / 3600)}h ago`;
}

/** The run timer: "4m 07s", then "1h 02m" past the hour. */
export function elapsed(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds));
  const hours = Math.floor(whole / 3600);
  const minutes = Math.floor((whole % 3600) / 60);
  const secs = whole % 60;
  if (hours > 0) {
    return `${hours}h ${String(minutes).padStart(2, '0')}m`;
  }
  return `${minutes}m ${String(secs).padStart(2, '0')}s`;
}
