/* All Chart.js charts plus the hand-drawn weekly heatmap. */
const Charts = (() => {
  const charts = {};
  const YELLOW = "#f5b301";
  const BLUE = "#2463c7";
  const INK = "#1d2433";

  Chart.defaults.font.family = "'Segoe UI', system-ui, sans-serif";
  Chart.defaults.color = "#5f6b7a";
  Chart.defaults.maintainAspectRatio = false;

  function draw(id, config) {
    if (charts[id]) charts[id].destroy();
    charts[id] = new Chart(document.getElementById(id), config);
  }

  function hourly(rows) {
    draw("hourly-chart", {
      data: {
        labels: rows.map((r) => r.hour + "h"),
        datasets: [
          { type: "bar", label: "Trips", data: rows.map((r) => r.trips),
            backgroundColor: YELLOW, yAxisID: "y", order: 2 },
          { type: "line", label: "Avg speed (km/h)", data: rows.map((r) => r.avg_speed_kmh),
            borderColor: BLUE, backgroundColor: BLUE, tension: 0.3, yAxisID: "speed", order: 1 },
        ],
      },
      options: {
        interaction: { mode: "index", intersect: false },
        scales: {
          y: { title: { display: true, text: "Trips" }, beginAtZero: true },
          speed: { position: "right", title: { display: true, text: "km/h" },
                   grid: { drawOnChartArea: false }, beginAtZero: true },
        },
      },
    });
  }

  function speedSpread(data) {
    const periods = data.periods;
    const labels = periods.map((p) => Fmt.period(p.time_period));
    draw("spread-chart", {
      type: "bar",
      data: {
        labels,
        datasets: [
          { label: "10th–90th percentile", data: periods.map((p) => [p.p10, p.p90]),
            backgroundColor: "#c9d1dc", barPercentage: 0.12, grouped: false, order: 3 },
          { label: "Middle 50% (Q1–Q3)", data: periods.map((p) => [p.q1, p.q3]),
            backgroundColor: "rgba(36, 99, 199, 0.55)", barPercentage: 0.5, grouped: false, order: 2 },
          { type: "line", label: "Median", data: periods.map((p) => p.median), showLine: false,
            pointStyle: "line", pointRadius: 22, pointBorderWidth: 3, borderColor: INK, order: 1 },
        ],
      },
      options: {
        scales: { y: { title: { display: true, text: "km/h" }, beginAtZero: true } },
        plugins: {
          tooltip: {
            callbacks: {
              label: (ctx) => {
                const p = periods[ctx.dataIndex];
                if (ctx.datasetIndex === 2) return `Median ${p.median} km/h (n=${Fmt.int(p.sample_size)})`;
                const [a, b] = ctx.raw;
                return `${ctx.dataset.label}: ${a}–${b} km/h`;
              },
            },
          },
        },
      },
    });
  }

  function distance(rows) {
    draw("distance-chart", {
      data: {
        labels: rows.map((r) => r.label),
        datasets: [
          { type: "bar", label: "Trips", data: rows.map((r) => r.trips),
            backgroundColor: YELLOW, yAxisID: "y", order: 2 },
          { type: "line", label: "Avg minutes", data: rows.map((r) => r.avg_duration_min),
            borderColor: INK, backgroundColor: INK, yAxisID: "minutes", order: 1, spanGaps: true },
        ],
      },
      options: {
        interaction: { mode: "index", intersect: false },
        scales: {
          y: { beginAtZero: true, title: { display: true, text: "Trips" } },
          minutes: { position: "right", beginAtZero: true, grid: { drawOnChartArea: false },
                     title: { display: true, text: "Minutes" } },
        },
      },
    });
  }

  function quality(rows) {
    draw("quality-chart", {
      type: "bar",
      data: {
        labels: rows.map((r) => r.reason.replace(/_/g, " ")),
        datasets: [{ label: "Rows excluded", data: rows.map((r) => r.rows), backgroundColor: "#c4432b" }],
      },
      options: { indexAxis: "y", plugins: { legend: { display: false } },
                 scales: { x: { type: "logarithmic", title: { display: true, text: "Rows (log scale)" } } } },
    });
  }

  /* Colour helpers for the heatmap */
  function mix(a, b, t) {
    return a.map((v, i) => Math.round(v + (b[i] - v) * t));
  }
  function scale(stops, t) {
    t = Math.max(0, Math.min(1, t));
    const step = 1 / (stops.length - 1);
    const i = Math.min(stops.length - 2, Math.floor(t / step));
    return `rgb(${mix(stops[i], stops[i + 1], (t - i * step) / step).join(",")})`;
  }
  const TRIP_STOPS = [[248, 249, 251], [255, 224, 130], [245, 179, 1], [140, 70, 0]];
  const SPEED_STOPS = [[196, 67, 43], [245, 179, 1], [46, 160, 90]];

  function heatmap(data, metric) {
    const box = document.getElementById("heatmap");
    const values = {};
    data.cells.forEach((c) => { values[c.weekday + "-" + c.hour] = c; });
    const numbers = data.cells.map((c) => c[metric]).filter((v) => v !== null);
    const min = numbers.length ? Math.min(...numbers) : 0;
    const max = numbers.length ? Math.max(...numbers) : 1;
    const stops = metric === "trips" ? TRIP_STOPS : SPEED_STOPS;

    const parts = ['<div></div>'];
    for (let h = 0; h < 24; h++) parts.push(`<div class="hm-label">${h % 3 === 0 ? h : ""}</div>`);
    data.weekdays.forEach((day, d) => {
      parts.push(`<div class="hm-label">${day}</div>`);
      for (let h = 0; h < 24; h++) {
        const cell = values[d + "-" + h];
        const value = cell ? cell[metric] : null;
        const color = value === null ? "#f0f0f0" : scale(stops, (value - min) / ((max - min) || 1));
        const tip = cell ? `${day} ${h}:00 — ${Fmt.int(cell.trips)} trips, ${cell.avg_speed_kmh} km/h` : `${day} ${h}:00 — no trips`;
        parts.push(`<div class="hm-cell" style="background:${color}" title="${tip}"></div>`);
      }
    });
    box.innerHTML = parts.join("");
    const label = metric === "trips" ? "trips" : "km/h";
    document.getElementById("heatmap-legend").innerHTML =
      `<span>${Fmt.int(Math.round(min))} ${label}</span>` +
      `<span class="bar" style="background:linear-gradient(90deg,${[0, 0.33, 0.66, 1].map((t) => scale(stops, t)).join(",")})"></span>` +
      `<span>${Fmt.int(Math.round(max))} ${label}</span>`;
  }

  return { hourly, speedSpread, distance, quality, heatmap };
})();
