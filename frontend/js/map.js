/* Leaflet maps: the zones overview and the single-trip map in the dialog. */
const Maps = (() => {
  const NYC = [40.74, -73.94];
  const TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
  const ATTRIBUTION = "&copy; <a href=\"https://www.openstreetmap.org/copyright\">OpenStreetMap</a> contributors";
  let zoneMap, zoneLayer, routeLayer, tripMap, tripLayer;

  function base(id, zoom) {
    const map = L.map(id, { scrollWheelZoom: false }).setView(NYC, zoom);
    L.tileLayer(TILE_URL, { attribution: ATTRIBUTION, maxZoom: 18 }).addTo(map);
    return map;
  }

  function init() {
    zoneMap = base("map", 11);
    zoneLayer = L.layerGroup().addTo(zoneMap);
    routeLayer = L.layerGroup().addTo(zoneMap);
  }

  function showZones(zones, mode) {
    zoneLayer.clearLayers();
    if (!zones.length) return;
    const counts = zones.map((z) => z.trips);
    const maxTrips = Math.max(...counts);
    zones.forEach((z, i) => {
      const radius = mode === "slow" ? 9 : 6 + 22 * Math.sqrt(z.trips / maxTrips);
      const color = mode === "slow" ? "#c4432b" : mode === "dropoff" ? "#2463c7" : "#f5b301";
      L.circleMarker([z.center_lat, z.center_lon], {
        radius, color: "#1d2433", weight: 1, fillColor: color, fillOpacity: 0.75,
      }).bindTooltip(
        `<strong>#${i + 1} ${Fmt.zone(z)}</strong><br>${Fmt.int(z.trips)} trips · ${z.avg_speed_kmh} km/h avg`,
      ).addTo(zoneLayer);
    });
  }

  function showRoutes(routes) {
    routeLayer.clearLayers();
    routes.forEach((r) => {
      L.polyline([[r.pickup.center_lat, r.pickup.center_lon], [r.dropoff.center_lat, r.dropoff.center_lon]],
        { color: "#1d2433", weight: 2, opacity: 0.55, dashArray: "4 4" })
        .bindTooltip(`${Fmt.int(r.trips)} trips · ${r.avg_duration_min} min`).addTo(routeLayer);
    });
  }

  function showTrip(trip) {
    if (!tripMap) {
      tripMap = base("trip-map", 12);
      tripLayer = L.layerGroup().addTo(tripMap);
    }
    tripMap.invalidateSize();
    tripLayer.clearLayers();
    const a = [trip.pickup_lat, trip.pickup_lon];
    const b = [trip.dropoff_lat, trip.dropoff_lon];
    L.circleMarker(a, { radius: 8, color: "#1d2433", fillColor: "#2ea05a", fillOpacity: 1 })
      .bindTooltip("Pickup").addTo(tripLayer);
    L.circleMarker(b, { radius: 8, color: "#1d2433", fillColor: "#c4432b", fillOpacity: 1 })
      .bindTooltip("Drop-off").addTo(tripLayer);
    L.polyline([a, b], { color: "#1d2433", dashArray: "5 5" }).addTo(tripLayer);
    tripMap.fitBounds([a, b], { padding: [30, 30], maxZoom: 15 });
  }

  return { init, showZones, showRoutes, showTrip };
})();
