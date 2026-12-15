/* Talks to the Flask API and keeps the current filter state. */
const Api = (() => {
  let filters = {};

  function setFilters(next) { filters = next; }

  function queryString(extra = {}) {
    const params = new URLSearchParams();
    Object.entries({ ...filters, ...extra }).forEach(([key, value]) => {
      if (value !== "" && value !== null && value !== undefined) params.set(key, value);
    });
    const text = params.toString();
    return text ? "?" + text : "";
  }

  async function get(path, extra = {}) {
    const url = path + queryString(extra);
    const response = await fetch(url);
    const body = await response.json();
    if (!response.ok) throw new Error(body.error || "Request failed: " + response.status);
    return body;
  }

  return { setFilters, get };
})();

const Fmt = {
  int: (n) => (n === null || n === undefined ? "–" : Number(n).toLocaleString()),
  num: (n, d = 1) => (n === null || n === undefined ? "–" : Number(n).toFixed(d)),
  minutes: (seconds) => (seconds / 60).toFixed(1),
  period: (code) => ({
    late_night: "Late night", morning_rush: "Morning rush", midday: "Midday",
    evening_rush: "Evening rush", night: "Night",
  }[code] || code),
  zone: (z) => z.airport || `${z.center_lat.toFixed(3)}, ${z.center_lon.toFixed(3)}`,
};
