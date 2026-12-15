/* Wires the filters, charts, map and trip table together. */
(() => {
  const state = { sort: "pickup_datetime", order: "desc", page: 1, pages: 1,
                  heatMetric: "trips", mapSide: "pickup", heatData: null };
  const $ = (id) => document.getElementById(id);

  function readFilters() {
    const form = $("filter-form");
    const data = Object.fromEntries(new FormData(form).entries());
    data.include_suspicious = data.exclude_suspicious ? "0" : "";
    delete data.exclude_suspicious;
    return data;
  }

  function showError(error) {
    console.error(error);
    $("filter-error").textContent = error.message;
  }

  async function loadMeta() {
    const meta = await Api.get("/api/meta");
    $("meta-trips").textContent = Fmt.int(meta.trips);
    $("meta-range").textContent = `${meta.first_date} to ${meta.last_date}`;
    const form = $("filter-form");
    ["start_date", "end_date"].forEach((name) => {
      form.elements[name].min = meta.first_date;
      form.elements[name].max = meta.last_date;
    });
  }

  async function loadSummary() {
    const s = await Api.get("/api/summary");
    $("kpi-trips").textContent = Fmt.int(s.trips);
    $("kpi-duration").textContent = Fmt.num(s.avg_duration_min);
    $("kpi-distance").textContent = Fmt.num(s.avg_distance_km, 2);
    $("kpi-speed").textContent = Fmt.num(s.avg_speed_kmh);
    $("kpi-airport").textContent = s.airport_share_pct === null ? "–" : s.airport_share_pct + "%";
  }

  async function loadCharts() {
    const [hourly, heat, spread, distance] = await Promise.all([
      Api.get("/api/stats/hourly"),
      Api.get("/api/stats/weekly-heatmap"),
      Api.get("/api/stats/speed-spread"),
      Api.get("/api/stats/distance-histogram"),
    ]);
    Charts.hourly(hourly);
    state.heatData = heat;
    Charts.heatmap(heat, state.heatMetric);
    Charts.speedSpread(spread);
    Charts.distance(distance);
  }

  async function loadPlaces() {
    const captions = {
      pickup: "The busiest ~1 km pickup zones, ranked with a hand-written min-heap (top-k).",
      dropoff: "The busiest drop-off zones: where the city's trips end.",
      slow: "Zones with the slowest average pickup speed (at least 50 trips): congestion hot spots.",
    };
    $("map-caption").textContent = captions[state.mapSide];
    const zonesRequest = state.mapSide === "slow"
      ? Api.get("/api/zones/slowest", { k: 15, min_trips: 50 })
      : Api.get("/api/zones/top", { side: state.mapSide, k: 20 });
    const [zones, routes] = await Promise.all([zonesRequest, Api.get("/api/routes/top", { k: 10 })]);
    Maps.showZones(zones.zones, state.mapSide);
    Maps.showRoutes(routes.routes);
    $("routes-body").innerHTML = routes.routes.map((r, i) => `
      <tr><td>${i + 1}</td><td>${Fmt.zone(r.pickup)} → ${Fmt.zone(r.dropoff)}</td>
      <td>${Fmt.int(r.trips)}</td><td>${r.avg_duration_min}</td><td>${r.avg_speed_kmh}</td></tr>`).join("")
      || '<tr><td colspan="5">No routes for these filters.</td></tr>';
  }

  async function loadTrips() {
    const data = await Api.get("/api/trips",
      { sort: state.sort, order: state.order, page: state.page, page_size: 20 });
    state.pages = data.pages;
    $("trips-count").textContent = `${Fmt.int(data.total)} matching trips`;
    $("page-info").textContent = `Page ${Fmt.int(data.page)} of ${Fmt.int(data.pages)}`;
    $("prev-page").disabled = data.page <= 1;
    $("next-page").disabled = data.page >= data.pages;
    $("trips-body").innerHTML = data.trips.map((t) => `
      <tr data-id="${t.trip_id}" tabindex="0">
        <td>${t.pickup_datetime}</td>
        <td>${Fmt.minutes(t.trip_duration_s)}</td>
        <td>${Fmt.num(t.distance_km, 2)}</td>
        <td>${Fmt.num(t.avg_speed_kmh)}</td>
        <td>${t.passenger_count}</td>
        <td>${Fmt.period(t.time_period)}</td>
        <td>${t.is_airport_trip ? '<span class="tag airport">airport</span>' : ""}${
          t.is_suspicious ? '<span class="tag suspicious">suspicious</span>' : ""}</td>
      </tr>`).join("") || '<tr><td colspan="7">No trips match these filters.</td></tr>';
    document.querySelectorAll("#trips-table th[data-sort]").forEach((th) => {
      th.classList.toggle("sorted-asc", th.dataset.sort === state.sort && state.order === "asc");
      th.classList.toggle("sorted-desc", th.dataset.sort === state.sort && state.order === "desc");
    });
  }

  async function loadQuality() {
    const q = await Api.get("/api/data-quality");
    const pct = q.raw_rows ? ((100 * q.excluded_rows) / q.raw_rows).toFixed(2) : "0";
    $("quality-summary").textContent =
      `${Fmt.int(q.raw_rows)} raw rows → ${Fmt.int(q.kept_rows)} kept. ` +
      `${Fmt.int(q.excluded_rows)} rows (${pct}%) were excluded and ` +
      `${Fmt.int(q.suspicious_rows)} kept but flagged as suspicious ` +
      `(speed outside ${q.speed_outlier_rule.suspicious_low_kmh}–${q.speed_outlier_rule.suspicious_high_kmh} km/h).`;
    Charts.quality(q.excluded_by_reason);
  }

  async function openTrip(id) {
    try {
      const t = await Api.get("/api/trips/" + encodeURIComponent(id));
      $("dialog-title").textContent = `Trip ${t.trip_id}`;
      const speedDiff = t.avg_speed_kmh - t.hour_avg_speed_kmh;
      const rows = [
        ["Pickup", t.pickup_datetime], ["Drop-off", t.dropoff_datetime],
        ["Duration", `${t.duration_min} min (hour avg ${t.hour_avg_duration_min})`],
        ["Distance", `${Fmt.num(t.distance_km, 2)} km straight line`],
        ["Speed", `${Fmt.num(t.avg_speed_kmh)} km/h (${speedDiff >= 0 ? "+" : ""}${Fmt.num(speedDiff)} vs hour avg)`],
        ["Passengers", t.passenger_count], ["Period", t.time_period_label],
        ["Vendor", t.vendor_name],
        ["Airport", t.pickup_airport || t.dropoff_airport || "No"],
        ["Stored offline", t.store_and_fwd ? "Yes" : "No"],
        ["Suspicious", t.is_suspicious ? "Yes (unusual speed)" : "No"],
      ];
      $("trip-details").innerHTML = rows.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("");
      $("trip-dialog").showModal();
      Maps.showTrip(t);
    } catch (error) { showError(error); }
  }

  async function refresh() {
    $("filter-error").textContent = "";
    document.querySelector("main").classList.add("loading");
    Api.setFilters(readFilters());
    state.page = 1;
    try {
      await Promise.all([loadSummary(), loadCharts(), loadPlaces(), loadTrips()]);
    } catch (error) {
      showError(error);
    } finally {
      document.querySelector("main").classList.remove("loading");
    }
  }

  function bindEvents() {
    $("filter-form").addEventListener("submit", (e) => { e.preventDefault(); refresh(); });
    $("filter-form").addEventListener("reset", () => setTimeout(refresh, 0));

    document.querySelectorAll("[data-metric]").forEach((btn) => btn.addEventListener("click", () => {
      document.querySelectorAll("[data-metric]").forEach((b) => b.classList.toggle("active", b === btn));
      state.heatMetric = btn.dataset.metric;
      if (state.heatData) Charts.heatmap(state.heatData, state.heatMetric);
    }));

    document.querySelectorAll("[data-side]").forEach((btn) => btn.addEventListener("click", () => {
      document.querySelectorAll("[data-side]").forEach((b) => b.classList.toggle("active", b === btn));
      state.mapSide = btn.dataset.side;
      loadPlaces().catch(showError);
    }));

    document.querySelectorAll("#trips-table th[data-sort]").forEach((th) => {
      th.tabIndex = 0;
      const sortBy = () => {
        if (state.sort === th.dataset.sort) state.order = state.order === "asc" ? "desc" : "asc";
        else { state.sort = th.dataset.sort; state.order = "desc"; }
        state.page = 1;
        loadTrips().catch(showError);
      };
      th.addEventListener("click", sortBy);
      th.addEventListener("keydown", (e) => { if (e.key === "Enter") sortBy(); });
    });

    $("prev-page").addEventListener("click", () => { state.page -= 1; loadTrips().catch(showError); });
    $("next-page").addEventListener("click", () => { state.page += 1; loadTrips().catch(showError); });

    const body = $("trips-body");
    body.addEventListener("click", (e) => {
      const row = e.target.closest("tr[data-id]");
      if (row) openTrip(row.dataset.id);
    });
    body.addEventListener("keydown", (e) => {
      const row = e.target.closest("tr[data-id]");
      if (row && e.key === "Enter") openTrip(row.dataset.id);
    });
    $("dialog-close").addEventListener("click", () => $("trip-dialog").close());
  }

  document.addEventListener("DOMContentLoaded", async () => {
    Maps.init();
    bindEvents();
    try {
      await loadMeta();
      await Promise.all([refresh(), loadQuality()]);
    } catch (error) { showError(error); }
  });
})();
