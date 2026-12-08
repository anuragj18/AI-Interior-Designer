(function () {
  var TABS = [["plan", "Plan"], ["furniture", "Furniture"], ["lighting", "Lighting"], ["rcp", "Ceiling"],
              ["electrical", "Electrical"], ["hvac", "HVAC"], ["plumbing", "Plumbing"], ["fire", "Fire safety"],
              ["cctv", "CCTV"], ["3d", "3D view"]];
  var ROOM_FILL = {
    living: "var(--sand)",
    kitchen: "var(--peach)",
    bedroom: "var(--sky)",
    bathroom: "var(--mint)",
    hall: "var(--fog)"
  };
  var state = {
    cands: [],
    sel: null,
    tab: "plan",
    sceneData: null,
    details: {},
    sheetInfo: {},
    planMode: "vec",
    showDims: true,
    blueprintDark: true,
    hiRoom: null
  };
  var $ = function (id) { return document.getElementById(id); };

  $("bud").oninput = function () { $("budv").textContent = parseFloat(this.value).toFixed(2); };

  function updateSummaryMetrics() {
    var w = Math.max(+$("pw").value || 0, 0), d = Math.max(+$("pd").value || 0, 0);
    var bw = Math.max(w - 4, 0), bd = Math.max(d - 5, 0);
    var bed = $("bed").value, bath = $("bath").value;
    if ($("mPlot")) $("mPlot").textContent = Math.round(w * d) + " m\u00b2";
    if ($("mBuild")) $("mBuild").textContent = Math.round(bw * bd) + " m\u00b2";
    if ($("mProg")) $("mProg").textContent = bed + " Bed \u00b7 " + bath + " Bath";
    if ($("heroLivePill")) {
      $("heroLivePill").innerHTML = "<span class='hero-live-dot' aria-hidden='true'></span><span>" +
        w + " \u00d7 " + d + " m \u00b7 " + bed + " Bed \u00b7 " + bath + " Bath</span>";
    }
  }

  // Segmented controls replace the bedroom / bathroom selects (the select stays as the source of truth).
  var segSyncs = [];
  Array.prototype.forEach.call(document.querySelectorAll("select[data-seg]"), function (sel) {
    var seg = document.createElement("div"); seg.className = "seg"; seg.setAttribute("role", "radiogroup");
    seg.setAttribute("aria-label", sel.previousElementSibling ? sel.previousElementSibling.textContent : "");
    sel.classList.add("sr"); sel.tabIndex = -1; sel.setAttribute("aria-hidden", "true");
    Array.prototype.forEach.call(sel.options, function (o) {
      var b = document.createElement("button"); b.type = "button"; b.textContent = o.value; b.setAttribute("role", "radio");
      b.onclick = function () { sel.value = o.value; sync(); updateSummaryMetrics(); };
      seg.appendChild(b);
    });
    function sync() { Array.prototype.forEach.call(seg.children, function (b) { b.setAttribute("aria-checked", b.textContent === sel.value ? "true" : "false"); }); }
    sel.parentNode.appendChild(seg); sync();
    segSyncs.push(sync);
  });
  function syncAllSegs() { segSyncs.forEach(function (fn) { fn(); }); }

  // Live plot preview: plot outline, setbacks (3 m front, 2 m other sides) and street edge.
  function drawPlot() {
    var w = Math.max(+$("pw").value || 0, 1), d = Math.max(+$("pd").value || 0, 1);
    var W = 296, H = 176, padX = 26, padTop = 14, padBot = 50;
    var k = Math.min((W - 2 * padX) / w, (H - padTop - padBot) / d);
    var pw = w * k, pd = d * k, x = (W - pw) / 2, y = padTop;
    var sx = Math.min(2 * k, pw / 2 - 1), sf = Math.min(3 * k, pd / 2 - 1), st = Math.min(2 * k, pd / 2 - 1);
    var bw = Math.max(w - 4, 0), bd = Math.max(d - 5, 0);
    $("plotprev").innerHTML =
      "<rect x='0' y='" + (y + pd + 8) + "' width='" + W + "' height='" + (H - y - pd - 8) + "' style='fill:var(--street)'/>" +
      "<text x='" + W / 2 + "' y='" + (H - 9) + "' text-anchor='middle' font-size='10' font-weight='600' style='fill:var(--ink-3)' font-family='system-ui,sans-serif'>Street</text>" +
      "<rect x='" + x + "' y='" + y + "' width='" + pw + "' height='" + pd + "' style='fill:var(--card);stroke:var(--wall)' stroke-width='1.5'/>" +
      "<rect x='" + (x + sx) + "' y='" + (y + st) + "' width='" + (pw - 2 * sx) + "' height='" + (pd - st - sf) + "' style='fill:var(--brand-t);stroke:var(--brand)' stroke-width='1.2' stroke-dasharray='4 3'/>" +
      "<text x='" + W / 2 + "' y='" + (y + st + (pd - st - sf) / 2 + 4) + "' text-anchor='middle' font-size='10' font-weight='600' style='fill:var(--brand-ink)' font-family='system-ui,sans-serif'>" +
      (bw * k > 90 ? "Buildable " : "") + (+bw.toFixed(1)) + " &times; " + (+bd.toFixed(1)) + " m</text>" +
      "<text x='" + W / 2 + "' y='" + (y + pd + 22) + "' text-anchor='middle' font-size='10' style='fill:var(--ink-2)' font-family='system-ui,sans-serif'>" + w + " m</text>" +
      "<text x='" + (x - 6) + "' y='" + (y + pd / 2) + "' text-anchor='middle' font-size='10' style='fill:var(--ink-2)' font-family='system-ui,sans-serif' transform='rotate(-90 " + (x - 6) + " " + (y + pd / 2) + ")'>" + d + " m</text>";
    updateSummaryMetrics();
  }
  $("pw").oninput = $("pd").oninput = drawPlot; drawPlot();

  // Hero space-focus preset pills (Living, Bedroom, Workspace)
  var HERO_PRESETS = {
    living: {
      tag: "\u2726 Living Focus \u00b7 Open Daylight Flow",
      title: "Spaces Designed for Modern Living",
      desc: "Crafted with exact geometry, verified against hard architectural rules, and turned into eight technical sheets plus an interactive 3D model.",
      pw: 20, pd: 15, bed: "2", bath: "2", bud: 1.0,
      prefs: ["ensuite_master", "open_kitchen", "living_front"]
    },
    bedroom: {
      tag: "\u2726 Bedroom Suite \u00b7 Private Sanctuary",
      title: "Calm Suites & En-Suite Privacy",
      desc: "Prioritize generous bedrooms, direct master en-suite adjacency, and natural cross-ventilation windows on every habitable room.",
      pw: 22, pd: 16, bed: "3", bath: "2", bud: 1.15,
      prefs: ["ensuite_master", "living_front"]
    },
    workspace: {
      tag: "\u2726 Flexible Residence \u00b7 Studio Ready",
      title: "Balanced Homes With Studio Room",
      desc: "Extra floor capacity and clean circulation halls designed for focused work zones, balanced lighting, and acoustic separation.",
      pw: 24, pd: 16, bed: "3", bath: "3", bud: 1.25,
      prefs: ["ensuite_master", "open_kitchen", "living_front"]
    }
  };

  function applyBriefValues(cfg) {
    if (cfg.pw) $("pw").value = cfg.pw;
    if (cfg.pd) $("pd").value = cfg.pd;
    if (cfg.bed) $("bed").value = String(cfg.bed);
    if (cfg.bath) $("bath").value = String(cfg.bath);
    if (cfg.bud) { $("bud").value = cfg.bud; $("budv").textContent = parseFloat(cfg.bud).toFixed(2); }
    if (cfg.prefs) {
      Array.prototype.forEach.call(document.querySelectorAll(".pref"), function (c) {
        c.checked = cfg.prefs.indexOf(c.value) !== -1;
      });
    }
    syncAllSegs();
    drawPlot();
  }

  Array.prototype.forEach.call(document.querySelectorAll(".space-chip"), function (chip) {
    chip.addEventListener("click", function () {
      var key = chip.getAttribute("data-preset");
      var p = HERO_PRESETS[key];
      if (!p) return;
      Array.prototype.forEach.call(document.querySelectorAll(".space-chip"), function (c) {
        c.classList.toggle("active", c === chip);
      });
      if ($("heroTag")) $("heroTag").textContent = p.tag;
      if ($("heroTitle")) $("heroTitle").textContent = p.title;
      if ($("heroDesc")) $("heroDesc").textContent = p.desc;
      applyBriefValues(p);
    });
  });

  if ($("resetBrief")) {
    $("resetBrief").onclick = function () {
      applyBriefValues(HERO_PRESETS.living);
      $("n").value = "200";
      $("seed").value = "7";
      Array.prototype.forEach.call(document.querySelectorAll(".space-chip"), function (c) {
        c.classList.toggle("active", c.getAttribute("data-preset") === "living");
      });
    };
  }

  if ($("shuffleSeed")) {
    $("shuffleSeed").onclick = function () {
      $("seed").value = String(Math.floor(Math.random() * 9000) + 1);
    };
  }

  function api(path, opts) {
    return fetch(path, opts).then(function (r) {
      if (!r.ok) return r.json().catch(function () { return {}; }).then(function (j) { throw new Error(j.detail || r.statusText); });
      return r;
    });
  }

  function fetchLayoutDetail(id) {
    if (state.details[id]) return Promise.resolve(state.details[id]);
    return api("/api/candidates/" + id).then(function (r) { return r.json(); }).then(function (d) {
      state.details[id] = d;
      return d;
    });
  }

  function fetchSheetInfo(id, name) {
    var key = id + ":" + name;
    if (state.sheetInfo[key]) return Promise.resolve(state.sheetInfo[key]);
    return api("/api/candidates/" + id + "/sheet/" + name + "/info").then(function (r) { return r.json(); }).then(function (info) {
      state.sheetInfo[key] = info;
      return info;
    });
  }

  // Render crisp Vibranium-themed SVG floor plan (used both in ranked card thumbnails & main interactive viewer)
  function buildPlanSVG(d, opts) {
    opts = opts || {};
    var mini = !!opts.mini;
    var W = d.plot.width, D = d.plot.depth;
    var pad = mini ? 0.6 : 1.9;
    var vbX = -pad, vbY = -pad - (mini ? 0.4 : 0.8), vbW = W + 2 * pad, vbH = D + 2 * pad + (mini ? 0.6 : 1.4);
    var mapY = function (y) { return D - y; }; // plan y=0 is street (bottom)
    var env = d.envelope;
    var parts = [];
    parts.push("<svg viewBox='" + vbX + " " + vbY + " " + vbW + " " + vbH + "' xmlns='http://www.w3.org/2000/svg'>");

    // Street band at bottom (y=0 in plan coords -> mapY(0)=D)
    if (!mini) {
      parts.push("<rect x='" + vbX + "' y='" + (D + 0.15) + "' width='" + vbW + "' height='" + (pad + 0.6) + "' fill='var(--street)' opacity='0.75'/>");
      parts.push("<text x='" + (W / 2) + "' y='" + (D + 1.45) + "' text-anchor='middle' font-size='0.52' font-weight='700' letter-spacing='0.14' fill='var(--ink-3)'>STREET FRONT</text>");
    }

    // Plot boundary & dashed buildable setback envelope
    parts.push("<rect x='0' y='0' width='" + W + "' height='" + D + "' rx='0.18' fill='var(--surface-2)' stroke='var(--line-2)' stroke-width='" + (mini ? 0.14 : 0.09) + "'/>");
    parts.push("<rect x='" + env[0] + "' y='" + mapY(env[3]) + "' width='" + (env[2] - env[0]) + "' height='" + (env[3] - env[1]) + "' fill='none' stroke='var(--brand)' stroke-opacity='0.42' stroke-width='" + (mini ? 0.1 : 0.06) + "' stroke-dasharray='0.28 0.22'/>");

    // Rooms
    d.rooms.forEach(function (r) {
      var pts = r.polygon.map(function (p) { return p[0] + "," + mapY(p[1]); }).join(" ");
      var xs = r.polygon.map(function (p) { return p[0]; });
      var ys = r.polygon.map(function (p) { return p[1]; });
      var x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs);
      var y0 = Math.min.apply(null, ys), y1 = Math.max.apply(null, ys);
      var cx = (x0 + x1) / 2, cy = mapY((y0 + y1) / 2);
      var rw = (x1 - x0).toFixed(1), rh = (y1 - y0).toFixed(1);
      var fill = ROOM_FILL[r.type] || "var(--fog)";
      var hi = state.hiRoom === r.id ? " is-hi" : "";
      parts.push("<polygon class='" + (mini ? "" : "plan-room" + hi) + "' data-room='" + r.id + "' points='" + pts + "' fill='" + fill + "' fill-opacity='0.88' stroke='var(--wall)' stroke-width='" + (mini ? 0.2 : 0.14) + "' stroke-linejoin='miter'/>");
      if (!mini) {
        var fs = Math.min(0.46, Math.max(0.28, Math.min(x1 - x0, y1 - y0) * 0.13));
        parts.push("<g pointer-events='none' text-anchor='middle' fill='var(--ink)'>");
        parts.push("<text x='" + cx + "' y='" + (cy - (state.showDims ? 0.22 : 0.04)) + "' font-size='" + fs + "' font-weight='700'>" + r.name + "</text>");
        parts.push("<text x='" + cx + "' y='" + (cy + (state.showDims ? 0.24 : 0.36)) + "' font-size='" + (fs * 0.82) + "' fill='var(--ink-2)' font-weight='600'>" + r.area_m2.toFixed(1) + " m\u00b2</text>");
        if (state.showDims) {
          parts.push("<text x='" + cx + "' y='" + (cy + 0.66) + "' font-size='" + (fs * 0.72) + "' fill='var(--ink-3)'>" + rw + " \u00d7 " + rh + " m</text>");
        }
        parts.push("</g>");
      }
    });

    // Windows (warm bronze/sky glazing bars)
    d.windows.forEach(function (w) {
      parts.push("<line x1='" + w.p0[0] + "' y1='" + mapY(w.p0[1]) + "' x2='" + w.p1[0] + "' y2='" + mapY(w.p1[1]) + "' stroke='#6ea9d6' stroke-width='" + (mini ? 0.26 : 0.22) + "' stroke-linecap='butt'/>");
    });

    // Doors + swings
    d.doors.forEach(function (dr) {
      var x0 = dr.p0[0], y0 = mapY(dr.p0[1]), x1 = dr.p1[0], y1 = mapY(dr.p1[1]);
      parts.push("<line x1='" + x0 + "' y1='" + y0 + "' x2='" + x1 + "' y2='" + y1 + "' stroke='var(--surface-2)' stroke-width='" + (mini ? 0.28 : 0.24) + "' stroke-linecap='butt'/>");
      if (!mini) {
        var isEnt = dr.kind === "entrance";
        parts.push("<line x1='" + x0 + "' y1='" + y0 + "' x2='" + x1 + "' y2='" + y1 + "' stroke='" + (isEnt ? "var(--brass)" : "var(--brand-ink)") + "' stroke-width='0.08' stroke-dasharray='0.14 0.1'/>");
        if (isEnt) {
          var mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
          parts.push("<path d='M" + mx + " " + (my + 0.95) + " L" + mx + " " + (my + 0.2) + "' stroke='var(--brass)' stroke-width='0.11' stroke-linecap='round'/>");
          parts.push("<polygon points='" + mx + "," + (my + 0.08) + " " + (mx - 0.18) + "," + (my + 0.36) + " " + (mx + 0.18) + "," + (my + 0.36) + "' fill='var(--brass)'/>");
          parts.push("<text x='" + mx + "' y='" + (my + 1.32) + "' text-anchor='middle' font-size='0.38' font-weight='700' fill='var(--brass)'>ENTRY</text>");
        }
      }
    });

    // Outer dimensions
    if (!mini && state.showDims) {
      parts.push("<g stroke='var(--ink-3)' stroke-width='0.05' fill='var(--ink-2)' font-size='0.44' font-weight='600'>");
      parts.push("<line x1='0' y1='-0.65' x2='" + W + "' y2='-0.65'/>");
      parts.push("<text x='" + (W / 2) + "' y='-0.95' text-anchor='middle'>" + W + " m</text>");
      parts.push("<line x1='-0.65' y1='0' x2='-0.65' y2='" + D + "'/>");
      parts.push("<text x='-1.05' y='" + (D / 2) + "' text-anchor='middle' transform='rotate(-90 -1.05 " + (D / 2) + ")'>" + D + " m</text>");
      parts.push("</g>");
    }

    parts.push("</svg>");
    return parts.join("");
  }

  function runGenerate() {
    var prefs = Array.prototype.map.call(document.querySelectorAll(".pref:checked"), function (c) { return c.value; });
    var body = { n: +$("n").value, seed: +$("seed").value, top: 5,
                 brief: { plot_width: +$("pw").value, plot_depth: +$("pd").value, bedrooms: +$("bed").value,
                          bathrooms: +$("bath").value, budget_factor: +$("bud").value, preferences: prefs } };
    $("go").disabled = true; $("gotxt").textContent = "Generating...";
    $("status").innerHTML = "<div class='stat'>Generating and checking layouts. This can take 5-30 seconds.</div>";
    api("/api/generate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        var s = j.stats, rej = Object.keys(s.rejections_by_rule).map(function (k) {
          return k + " (" + (j.rules[k] || "") + "): " + s.rejections_by_rule[k]; }).join("; ");
        $("status").innerHTML = "<div class='stat'><b>" + s.valid + " of " + s.generated + "</b> layouts passed every hard rule (" +
          Math.round(s.validity_rate * 100) + "%) in " + s.seconds + " s.</div>" +
          (rej ? "<details><summary>Why layouts were rejected</summary><p>" + rej + "</p></details>" : "");
        state.cands = j.candidates;
        state.details = {};
        state.sheetInfo = {};
        renderCards();
        if (j.candidates.length) {
          select(j.candidates[0].id);
        } else {
          $("detail").style.display = "none"; $("results").style.display = "none"; $("empty").style.display = "";
          $("emptymsg").textContent = j.message || "No layout passed every rule. Try a larger plot or more candidates.";
        }
      })
      .catch(function (e) { $("status").innerHTML = "<div class='stat err'>Could not generate layouts: " + e.message + "</div>"; })
      .then(function () { $("go").disabled = false; $("gotxt").textContent = "Generate layouts"; });
  }

  $("go").onclick = runGenerate;

  function renderCards() {
    var el = $("cards"); el.innerHTML = "";
    $("results").style.display = state.cands.length ? "block" : "none";
    $("count").textContent = state.cands.length + " ranked candidates, best first";
    state.cands.forEach(function (c) {
      var d = document.createElement("button"); d.type = "button"; d.className = "card"; d.id = "card-" + c.id;
      d.setAttribute("aria-label", "Layout rank " + c.rank);
      var pct = Math.round(c.scores.S * 100);
      if (c.rank === 1) d.classList.add("top");
      d.innerHTML =
        "<div class='thumb' id='thumb-" + c.id + "'><span class='thumb-badge'>#" + c.rank + (c.rank === 1 ? " Best" : "") + "</span>" +
        "<span style='font-size:11.5px;color:var(--ink-3)'>Loading plan...</span></div>" +
        "<div class='meta'><div class='ring' style='--v:" + pct + "'><b>" + c.scores.S.toFixed(2) + "</b></div>" +
        "<div><div class='rank'>Rank " + c.rank + "</div>" + (c.rank === 1 ? "<span class='badge'>Best match</span>" : "<span style='font-size:11px;color:var(--ink-3)'>" + c.rooms.length + " rooms</span>") + "</div></div>" +
        "<div class='sm'><span>Fit error " + Math.round(c.scores.area_error * 100) + "%</span><span>Cost " + Math.round(c.scores.cost) + "</span></div>";
      d.onclick = function () { select(c.id); };
      el.appendChild(d);

      // Hydrate crisp theme-native vector thumbnail from /api/candidates/{id}
      fetchLayoutDetail(c.id).then(function (detail) {
        var box = $("thumb-" + c.id);
        if (box) {
          box.innerHTML = "<span class='thumb-badge'>#" + c.rank + (c.rank === 1 ? " Best" : "") + "</span>" + buildPlanSVG(detail, { mini: true });
        }
      }).catch(function () {});
    });
  }

  function setHighlightRoom(rid) {
    state.hiRoom = rid;
    Array.prototype.forEach.call(document.querySelectorAll(".plan-room"), function (el) {
      el.classList.toggle("is-hi", el.getAttribute("data-room") === rid);
    });
    Array.prototype.forEach.call(document.querySelectorAll(".room-chip"), function (el) {
      el.classList.toggle("is-hi", el.getAttribute("data-room") === rid);
    });
  }

  function renderRooms(rooms) {
    var el = $("roomsGrid");
    if (!el || !rooms || !rooms.length) return;
    el.innerHTML = rooms.map(function (r) {
      var diff = (r.area - r.target);
      var sign = diff >= 0 ? "+" : "";
      return "<div class='room-chip' data-room='" + r.id + "'><small>" + r.type + "</small><b>" + r.name + "</b><span>" +
        r.area + " m\u00b2 <span style='color:var(--ink-3)'>(" + sign + diff.toFixed(1) + " vs " + r.target + ")</span></span></div>";
    }).join("");
    Array.prototype.forEach.call(el.querySelectorAll(".room-chip"), function (chip) {
      var rid = chip.getAttribute("data-room");
      chip.addEventListener("mouseenter", function () { setHighlightRoom(rid); });
      chip.addEventListener("mouseleave", function () { setHighlightRoom(null); });
    });
  }

  function renderSummary(c, detail) {
    var el = $("outSummary");
    if (!el) return;
    var s = c.scores;
    var plotTxt = detail ? (detail.plot.width + " \u00d7 " + detail.plot.depth + " m") : ($("pw").value + " \u00d7 " + $("pd").value + " m");
    var openTxt = detail ? (detail.doors.length + " doors \u00b7 " + detail.windows.length + " windows") : (c.rooms.length + " rooms");
    el.innerHTML =
      "<div class='out-title-wrap'>" +
        "<span class='out-score-pill'>Rank #" + c.rank + " &middot; Score " + s.S.toFixed(2) + "</span>" +
        "<span class='out-valid-pill'>&#10003; Valid H1&ndash;H9</span>" +
      "</div>" +
      "<div class='out-stats'>" +
        "<span class='out-stat'>Plot <b>" + plotTxt + "</b></span>" +
        "<span class='out-stat'>Area error <b>" + Math.round(s.area_error * 100) + "%</b></span>" +
        "<span class='out-stat'>Cost <b>" + Math.round(s.cost) + "</b></span>" +
        "<span class='out-stat'><b>" + openTxt + "</b></span>" +
      "</div>";
  }

  function select(id) {
    state.sel = id;
    state.hiRoom = null;
    Array.prototype.forEach.call(document.querySelectorAll(".card"), function (c) { c.classList.toggle("sel", c.id === "card-" + id); });
    $("empty").style.display = "none"; $("detail").style.display = "block";
    var c = state.cands.filter(function (x) { return x.id === id; })[0], s = c.scores;
    $("dl").innerHTML = "<a href='/api/candidates/" + id + "/export.pdf'>PDF</a><a href='/api/candidates/" + id +
      "/export.dxf'>DXF</a><a href='/api/candidates/" + id + "/export.json'>JSON</a>";
    renderSummary(c, state.details[id]);
    renderRooms(c.rooms);
    var NAMES = [["V", "Passes hard rules"], ["A", "Room adjacency"], ["C", "Circulation"], ["F", "Area and shape fit"], ["B", "Budget"], ["P", "Your preferences"]];
    $("meters").innerHTML = NAMES.map(function (k) {
      var v = s[k[0]];
      return "<div class='meter'><div class='lbl'><span>" + k[1] + "</span><b>" + Math.round(v * 100) + "%</b></div><div class='bar'><i class='" + (v >= 0.75 ? "" : v >= 0.5 ? "mid" : "low") + "' style='width:" + Math.round(v * 100) + "%'></i></div></div>";
    }).join("");
    fetchLayoutDetail(id).then(function (detail) {
      if (state.sel === id) {
        renderSummary(c, detail);
        if (state.tab === "plan" && state.planMode === "vec") renderVectorPlan(detail);
      }
    }).catch(function () {});
    renderTabs(); show(state.tab);
  }

  function renderVectorPlan(detail) {
    var host = $("planvec");
    if (!host || !detail) return;
    host.innerHTML = buildPlanSVG(detail, { mini: false }) +
      "<div class='plan-legend'>" +
        "<div class='legend-items'>" +
          "<span class='legend-dot'><i class='legend-swatch' style='background:var(--sand)'></i>Living</span>" +
          "<span class='legend-dot'><i class='legend-swatch' style='background:var(--peach)'></i>Kitchen</span>" +
          "<span class='legend-dot'><i class='legend-swatch' style='background:var(--sky)'></i>Bedrooms</span>" +
          "<span class='legend-dot'><i class='legend-swatch' style='background:var(--mint)'></i>Bathrooms</span>" +
          "<span class='legend-dot'><i class='legend-swatch' style='background:var(--fog)'></i>Hall</span>" +
          "<span class='legend-dot'><i class='legend-swatch' style='background:#6ea9d6'></i>Windows</span>" +
        "</div>" +
        "<span>Hover any room to inspect areas</span>" +
      "</div>";
    Array.prototype.forEach.call(host.querySelectorAll(".plan-room"), function (poly) {
      var rid = poly.getAttribute("data-room");
      poly.addEventListener("mouseenter", function () { setHighlightRoom(rid); });
      poly.addEventListener("mouseleave", function () { setHighlightRoom(null); });
    });
  }

  function renderSheetMeta(info) {
    var box = $("sheetMeta");
    if (!box) return;
    if (!info) { box.style.display = "none"; box.innerHTML = ""; return; }
    var pills = Object.keys(info.stats || {}).filter(function (k) { return k !== "ac_points"; }).map(function (k) {
      var val = info.stats[k];
      if (typeof val === "object") val = Object.keys(val).map(function (sub) { return sub + ": " + val[sub]; }).join(", ");
      return "<span class='sheet-stat-pill'>" + k.replace(/_/g, " ") + ": <b>" + val + "</b></span>";
    }).join("");
    var notes = (info.notes || []).map(function (n) { return "<li>" + n + "</li>"; }).join("");
    box.innerHTML = (pills ? "<div class='sheet-meta-grid'>" + pills + "</div>" : "") +
      (notes ? "<ul class='sheet-notes'>" + notes + "</ul>" : "");
    box.style.display = (pills || notes) ? "block" : "none";
  }

  function renderTabs() {
    var el = $("tabs"); el.innerHTML = "";
    TABS.forEach(function (t) {
      var b = document.createElement("button"); b.type = "button"; b.setAttribute("role", "tab");
      b.setAttribute("aria-selected", t[0] === state.tab ? "true" : "false");
      b.className = "tab" + (t[0] === "3d" ? " t3" : "") + (t[0] === state.tab ? " on" : ""); b.textContent = t[1];
      b.onclick = function () { show(t[0]); }; el.appendChild(b);
    });
  }

  function syncToolbarControls(tab) {
    var isPlan = tab === "plan";
    var is3d = tab === "3d";
    var isSheetPng = !is3d && !(isPlan && state.planMode === "vec");
    if ($("toggleVec")) {
      $("toggleVec").style.display = isPlan ? "" : "none";
      $("toggleVec").classList.toggle("active", state.planMode === "vec");
      $("toggleVec").textContent = state.planMode === "vec" ? "Interactive Plan" : "PNG Blueprint";
    }
    if ($("toggleDims")) {
      $("toggleDims").style.display = (isPlan && state.planMode === "vec") ? "" : "none";
      $("toggleDims").classList.toggle("active", state.showDims);
    }
    if ($("toggleBlueprint")) {
      var isDark = document.documentElement.getAttribute("data-theme") === "dark";
      $("toggleBlueprint").style.display = (isSheetPng && isDark) ? "" : "none";
      $("toggleBlueprint").classList.toggle("active", state.blueprintDark);
    }
    $("full").style.display = is3d ? "none" : "";
  }

  function show(tab) {
    state.tab = tab; renderTabs();
    var id = state.sel;
    $("info").textContent = "";
    var tl = TABS.filter(function (t) { return t[0] === tab; })[0][1];
    var cd = state.cands.filter(function (x) { return x.id === id; })[0];
    $("cap").innerHTML = tl + "<small>Rank " + cd.rank + " of " + state.cands.length + "</small>";
    syncToolbarControls(tab);

    if (tab === "3d") {
      $("planvec").style.display = "none";
      $("sheetimg").style.display = "none";
      $("sheetMeta").style.display = "none";
      $("three").style.display = "block";
      $("tools").style.display = "flex";
      load3d(id);
      return;
    }

    $("three").style.display = "none";
    $("tools").style.display = "none";

    var pngUrl = "/api/candidates/" + id + "/sheet/" + tab + ".png";
    $("full").href = pngUrl;

    if (tab === "plan" && state.planMode === "vec") {
      $("sheetimg").style.display = "none";
      $("sheetMeta").style.display = "none";
      $("planvec").style.display = "block";
      if (state.details[id]) renderVectorPlan(state.details[id]);
      else {
        $("planvec").innerHTML = "<p style='text-align:center;color:var(--ink-3);padding:40px 0'>Loading interactive floor plan...</p>";
        fetchLayoutDetail(id).then(function (d) { if (state.sel === id && state.tab === "plan") renderVectorPlan(d); });
      }
      return;
    }

    $("planvec").style.display = "none";
    $("sheetimg").style.display = "block";
    $("sheetimg").classList.toggle("blueprint-dark", state.blueprintDark);
    $("sheetimg").style.opacity = "0.55";
    $("sheetimg").onload = function () { $("sheetimg").style.opacity = "1"; };
    $("sheetimg").src = pngUrl;

    if (tab !== "plan") {
      fetchSheetInfo(id, tab).then(function (info) {
        if (state.sel === id && state.tab === tab) renderSheetMeta(info);
      }).catch(function () { renderSheetMeta(null); });
    } else {
      renderSheetMeta(null);
    }
  }

  if ($("toggleVec")) {
    $("toggleVec").onclick = function () {
      state.planMode = state.planMode === "vec" ? "png" : "vec";
      show("plan");
    };
  }
  if ($("toggleDims")) {
    $("toggleDims").onclick = function () {
      state.showDims = !state.showDims;
      syncToolbarControls("plan");
      if (state.sel && state.details[state.sel]) renderVectorPlan(state.details[state.sel]);
    };
  }
  if ($("toggleBlueprint")) {
    $("toggleBlueprint").onclick = function () {
      state.blueprintDark = !state.blueprintDark;
      syncToolbarControls(state.tab);
      $("sheetimg").classList.toggle("blueprint-dark", state.blueprintDark);
    };
  }

  // Keyboard navigation between tabs when tab bar is focused
  $("tabs").addEventListener("keydown", function (e) {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    var idx = TABS.map(function (t) { return t[0]; }).indexOf(state.tab);
    if (idx === -1) return;
    var next = e.key === "ArrowRight" ? (idx + 1) % TABS.length : (idx - 1 + TABS.length) % TABS.length;
    show(TABS[next][0]);
    var btns = $("tabs").querySelectorAll(".tab");
    if (btns[next]) btns[next].focus();
  });

  // ---------------------------------------------------------------- 3D
  var R = null;
  function sceneBg() { return document.documentElement.getAttribute("data-theme") === "dark" ? 0x130e0b : 0xebe4dc; }

  window.__onThemeChange = function () {
    if (R) R.scene.background = new THREE.Color(sceneBg());
    syncToolbarControls(state.tab);
  };

  function resetCameraView() {
    if (!R || !state.sceneData) return;
    var d = state.sceneData.plot;
    var cx = d.w / 2, cz = -d.d / 2;
    R.controls.target.set(cx, 0, cz);
    R.camera.position.set(cx, d.d * 1.15, cz + d.d * 0.95);
    R.controls.update();
  }

  if ($("resetCam")) $("resetCam").onclick = resetCameraView;

  function ensureRenderer() {
    if (R) return R;
    var host = $("three");
    var renderer;
    try { renderer = new THREE.WebGLRenderer({ antialias: true }); }
    catch (e) { host.innerHTML = "<p style='padding:20px'>WebGL is not available in this browser.</p>"; return null; }
    renderer.setPixelRatio(window.devicePixelRatio || 1);
    host.innerHTML = ""; host.appendChild(renderer.domElement);
    var scene = new THREE.Scene(); scene.background = new THREE.Color(sceneBg());
    var camera = new THREE.PerspectiveCamera(45, 1, 0.1, 300);
    var controls = new THREE.OrbitControls(camera, renderer.domElement);
    scene.add(new THREE.HemisphereLight(0xfff5ea, 0x6b5a4d, 0.88));
    var sun = new THREE.DirectionalLight(0xfff2e2, 0.58); sun.position.set(10, 25, 15); scene.add(sun);
    R = { renderer: renderer, scene: scene, camera: camera, controls: controls, house: null };
    function resize() {
      var w = host.clientWidth, h = host.clientHeight;
      if (w && h) { renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix(); }
    }
    window.addEventListener("resize", resize); R.resize = resize;
    (function loop() { requestAnimationFrame(loop); controls.update(); renderer.render(scene, camera); })();
    return R;
  }

  function load3d(id) {
    var r = ensureRenderer(); if (!r) return;
    $("info").textContent = "Loading 3D scene...";
    api("/api/candidates/" + id + "/scene.json").then(function (x) { return x.json(); }).then(function (data) {
      state.sceneData = data;
      if (r.house) r.scene.remove(r.house);
      r.house = SceneBuilder.buildHouse(THREE, data);
      r.scene.add(r.house);
      r.resize();
      resetCameraView();
      applyTools();
      $("info").textContent = "Drag to orbit, scroll to zoom, right-drag to pan. Furniture and lights are indicative.";
    }).catch(function (e) { $("info").textContent = "Error: " + e.message; });
  }

  function applyTools() {
    if (!R || !R.house) return;
    var g = R.house.userData.groups;
    g.furniture.visible = $("tFur").checked; g.labels.visible = $("tLab").checked; g.lights.visible = $("tLit").checked;
    g.walls.scale.y = $("tCut").checked ? 0.25 : 1; g.glass.visible = !$("tCut").checked;
  }
  ["tFur", "tLab", "tLit", "tCut"].forEach(function (id) { $(id).onchange = applyTools; });

  // Apply URL preset parameters if launched from Collections / Spaces pages
  (function initFromQuery() {
    if (!window.URLSearchParams) return;
    var q = new URLSearchParams(window.location.search);
    if (!q.has("pw") && !q.has("pd") && !q.has("bed") && !q.has("bath") && !q.has("bud")) return;
    applyBriefValues({
      pw: q.get("pw"),
      pd: q.get("pd"),
      bed: q.get("bed"),
      bath: q.get("bath"),
      bud: q.get("bud"),
      prefs: q.has("prefs") ? q.get("prefs").split(",").filter(Boolean) : null
    });
    if (q.get("autorun") === "1") {
      var studio = $("studio");
      if (studio && studio.scrollIntoView) studio.scrollIntoView();
      runGenerate();
    }
  })();
})();
