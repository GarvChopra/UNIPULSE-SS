// The map, in both the jobs it does. Leaflet is vendored; nothing here is a CDN.
//
// TWO JOBS, ONE FILE, because they share the tile setup and differ by five lines:
//
//   data-map="pick"  screen 3. Tap to place a pin, drag to correct. Writes the
//                    latitude and longitude into the two number fields, which
//                    stay visible and editable — the map is an easier way to
//                    fill them in, never the only way.
//   data-map="show"  report detail. One pin, no interaction.
//   data-map="cluster"  screen 4. Every report that has a point, as pins, framed
//                    to fit. This is the pattern assembling — six reports around
//                    one school wall — and it only reads that way at STREET
//                    zoom. A district view of the same rows is one dot.
//
// PROGRESSIVE, AND IT MATTERS HERE MORE THAN USUAL. Every element this touches
// is optional: with JavaScript off, or Leaflet failing to load, or the tiles
// never arriving, screen 3 is still a working form with two number fields and a
// "use my current location" button. The exact spot was optional to begin with
// (Q6 — a report is never refused for the want of one), so a dead map costs a
// convenience and never a report.
(function () {
  var nodes = document.querySelectorAll("[data-map]");
  if (!nodes.length || typeof L === "undefined") return;

  // Leaflet looks for its marker images relative to the script that loaded it.
  // Vendored under a path Leaflet cannot guess, so it is told explicitly —
  // without this the pin is invisible and nothing errors.
  L.Icon.Default.prototype.options.imagePath = nodes[0].dataset.icons;

  nodes.forEach(function (node) {
    // ── Cluster: every located report, framed to fit ────────────────────────
    if (node.dataset.map === "cluster") {
      var raw = document.getElementById("report-points");
      if (!raw) return;
      var points = JSON.parse(raw.textContent || "[]");
      if (!points.length) return;

      var pool = L.map(node, { scrollWheelZoom: false });
      L.tileLayer(node.dataset.tiles, {
        maxZoom: 19, attribution: node.dataset.attribution
      }).addTo(pool);

      var pins = points.map(function (p) {
        // textContent, never innerHTML: the popup carries a citizen's own words
        // and must never be able to become markup.
        var body = document.createElement("div");
        var line = document.createElement("p");
        line.textContent = p.text;
        var link = document.createElement("a");
        link.href = p.url;
        link.textContent = "Open this report";
        body.appendChild(line);
        body.appendChild(link);
        return L.marker([p.lat, p.lng]).bindPopup(body).addTo(pool);
      });

      // Frame the pins rather than guessing a zoom, so one report and fifty
      // both look right. maxZoom stops a single pin zooming to the rooftop.
      pool.fitBounds(L.featureGroup(pins).getBounds(), {
        padding: [30, 30], maxZoom: 18
      });
      return;
    }

    // ── The single-point maps: pick and show ────────────────────────────────
    // Everything below needs ONE coordinate pair. The cluster branch above
    // returns before these, because it carries no fallback point and the guard
    // a few lines down would otherwise send it away before it drew anything.
    var lat = parseFloat(node.dataset.lat);
    var lng = parseFloat(node.dataset.lng);
    var hasPoint = !isNaN(lat) && !isNaN(lng);

    // Somewhere to start when there is no point yet: the centre of the area the
    // person already chose, passed in by the template. Never a hardcoded city.
    var startLat = hasPoint ? lat : parseFloat(node.dataset.fallbackLat);
    var startLng = hasPoint ? lng : parseFloat(node.dataset.fallbackLng);
    if (isNaN(startLat) || isNaN(startLng)) return;

    var picking = node.dataset.map === "pick";
    var map = L.map(node, {
      scrollWheelZoom: picking,     // a display map must not swallow page scroll
      zoomControl: true,
      attributionControl: true
    }).setView([startLat, startLng], hasPoint ? 17 : 15);

    L.tileLayer(node.dataset.tiles, {
      maxZoom: 19,
      attribution: node.dataset.attribution
    }).addTo(map);

    var marker = hasPoint
      ? L.marker([lat, lng], { draggable: picking }).addTo(map)
      : null;

    if (!picking) return;

    var latField = document.getElementById("latitude");
    var lngField = document.getElementById("longitude");
    var said = document.getElementById("map-said");

    function write(position) {
      // Six decimals is about 0.1m — already finer than the pin can be placed.
      // More digits would only claim a precision nobody has.
      latField.value = position.lat.toFixed(6);
      lngField.value = position.lng.toFixed(6);
      if (said) said.textContent = "Spot set. Drag the pin to correct it, or clear the boxes to remove it.";
    }

    function place(position) {
      if (marker) {
        marker.setLatLng(position);
      } else {
        marker = L.marker(position, { draggable: true }).addTo(map);
        marker.on("dragend", function () { write(marker.getLatLng()); });
      }
      write(position);
    }

    if (marker) marker.on("dragend", function () { write(marker.getLatLng()); });
    map.on("click", function (event) { place(event.latlng); });

    // Typing in the boxes moves the pin, so the two are never out of step —
    // a map showing one place while the form submits another is the kind of
    // disagreement nobody notices until the data is wrong.
    function fromFields() {
      var a = parseFloat(latField.value);
      var b = parseFloat(lngField.value);
      if (isNaN(a) || isNaN(b)) return;
      place(L.latLng(a, b));
      map.setView([a, b]);
    }
    latField.addEventListener("change", fromFields);
    lngField.addEventListener("change", fromFields);

    // The geolocation button lives here now rather than in its own file: it
    // sets the same pin through the same path, so there is one way a point is
    // written and one place it can go wrong.
    var host = document.getElementById("locate-host");
    if (host && navigator.geolocation) {
      var button = document.createElement("button");
      button.type = "button";                    // must never submit the form
      button.className = "btn btn--sm btn--locate";
      button.innerHTML =
        '<svg class="ic" width="1em" height="1em" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/></svg> Use my current location';
      button.addEventListener("click", function () {
        if (said) said.textContent = "Asking your browser for your location…";
        navigator.geolocation.getCurrentPosition(
          function (pos) {
            var here = L.latLng(pos.coords.latitude, pos.coords.longitude);
            place(here);
            map.setView(here, 17);
          },
          function () {
            // Refusing is a normal answer, not an error. Say what to do next.
            if (said) said.textContent =
              "Your browser did not share a location. Tap the map instead, or leave this blank.";
          }
        );
      });
      host.appendChild(button);
    }
  });
})();
