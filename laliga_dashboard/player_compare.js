/* Player comparison page (player_compare.html). Reads data/<season>.js (LL_PLAYERS: season totals per player,
   crests) and team_pages/<season>.js (ppos: each starter's most common starting position, so a player is compared
   with their real position group instead of players.js `pos`, which is the last match's and often "Sub").
   Four views: player map (scatter), profile (percentile pizza + most similar players), player v player, best by
   position. URL: player_compare.html#<season>[/<Team @@ Player>]. */
(function () {
  "use strict";
  var IDX = window.LL_INDEX;
  window.LL_DATA = window.LL_DATA || { seasons: {} };
  window.LL_TEAMPAGE = window.LL_TEAMPAGE || {};
  var tooltip = document.getElementById("tooltip");
  var season, D, TP, ALL = [], POOL = [], group = "all", minsSel = "auto", pcX = "npxg", pcY = "xa", cur = null, vsA = null, vsB = null;

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function bi(en, he, tag) { tag = tag || "span"; return "<" + tag + ' data-he="' + esc(he) + '">' + esc(en) + "</" + tag + ">"; }
  function he() { return document.documentElement.getAttribute("data-site-lang") === "he"; }
  function load(src, cb) {
    var sc = document.createElement("script");
    sc.src = src + "?v=" + encodeURIComponent(IDX.v || "");
    sc.onload = cb; sc.onerror = cb;
    document.head.appendChild(sc);
  }
  function loadSeason(s, cb) {
    var need = 2, done = function () { if (--need === 0) cb(); };
    if (window.LL_DATA.seasons[s]) done(); else load("data/" + encodeURIComponent(s) + ".js", done);
    if (window.LL_TEAMPAGE[s]) done(); else load("team_pages/" + encodeURIComponent(s) + ".js", done);
  }
  function crestUrl(t) { return (D.crests || {})[t] || ""; }
  function key(p) { return p.team + " @@ " + p.name; }

  /* ---------- position groups (from the most common starting position) ---------- */
  var GROUPS = [["all", "All", "כולם"], ["CB", "Centre-backs", "בלמים"], ["FB", "Full-backs", "מגנים"], ["CM", "Central mids", "קשרים"],
    ["AM", "Attacking mids & wingers", "קשרים התקפיים וכנפיים"], ["FW", "Forwards", "חלוצים"], ["GK", "Keepers", "שוערים"]];
  var GCOL = { CB: "#9fd0ff", FB: "#7ad8c8", CM: "#ffb020", AM: "#c58cff", FW: "#d7ff3a", GK: "#b9bfc9", "?": "#5d636e" };
  function groupOf(code) {
    if (!code || code === "Sub") return "?";
    if (code === "GK") return "GK";
    if (code === "DC") return "CB";
    if (/^(DL|DR|DML|DMR)$/.test(code)) return "FB";
    if (/^(DMC|MC)$/.test(code)) return "CM";
    if (/^(AM[LCR]|ML|MR)$/.test(code)) return "AM";
    if (/^FW/.test(code)) return "FW";
    return "?";
  }

  /* ---------- metric catalogue: [key, group, en, he, per90?, dir (1 higher is better, -1 lower), decimals] ---------- */
  var CAT = { shoot: ["Shooting", "בעיטות"], create: ["Creating", "יצירה"], pass: ["Passing", "מסירות"], carry: ["Carrying", "הובלה"], def: ["Defending", "הגנה"], keep: ["Keeping", "שוערות"] };
  var CCOL = { shoot: "#d7ff3a", create: "#c58cff", pass: "#9fd0ff", carry: "#7ad8c8", def: "#ffb020", keep: "#b9bfc9" };
  var MET = [
    ["g", "shoot", "Goals", "שערים", 1, 1, 2], ["npxg", "shoot", "Non-penalty xG", "xG בלי פנדלים", 1, 1, 2],
    ["shots", "shoot", "Shots", "בעיטות", 1, 1, 2], ["sot", "shoot", "Shots on target", "בעיטות למסגרת", 1, 1, 2],
    ["a", "create", "Assists", "בישולים", 1, 1, 2], ["xa", "create", "xA", "xA", 1, 1, 2],
    ["keyPasses", "create", "Key passes", "מסירות מפתח", 1, 1, 2], ["xt_added_p90", "create", "xT added", "xT שנוסף", 0, 1, 3],
    ["passes", "pass", "Passes", "מסירות", 1, 1, 1], ["pass_pct", "pass", "Pass completion %", "דיוק מסירות %", 0, 1, 0],
    ["prog_passes", "pass", "Progressive passes", "מסירות מקדמות", 1, 1, 2],
    ["dribbles", "carry", "Take-ons won", "דריבלים מוצלחים", 1, 1, 2], ["prog_carries", "carry", "Progressive carries", "הובלות מקדמות", 1, 1, 2],
    ["touches", "carry", "Touches", "נגיעות", 1, 1, 1], ["dispossessed", "carry", "Dispossessed", "איבודי כדור", 1, -1, 2],
    ["tackles", "def", "Tackles", "תיקולים", 1, 1, 2], ["interceptions", "def", "Interceptions", "חטיפות", 1, 1, 2],
    ["clearances", "def", "Clearances", "הרחקות", 1, 1, 2], ["aerials", "def", "Aerials won", "דו־קרבות אוויר שנוצחו", 1, 1, 2],
    ["fouls", "def", "Fouls", "עבירות", 1, -1, 2],
    ["saves", "keep", "Saves", "הצלות", 1, 1, 2]
  ];
  var M = {}; MET.forEach(function (m) { M[m[0]] = { k: m[0], c: m[1], en: m[2], he: m[3], p90: !!m[4], dir: m[5], dp: m[6] }; });
  function lab(k) { return he() ? M[k].he : M[k].en; }
  function v(p, k) {
    var raw = p[k];
    if (raw == null) return null;
    return M[k].p90 ? raw / p.mins * 90 : raw;
  }
  function fmt(k, x) { return x == null ? "–" : x.toFixed(M[k].dp); }
  // metrics shown for a player: keepers get saves, outfielders don't
  function metricsFor(g) { return MET.map(function (m) { return m[0]; }).filter(function (k) { return g === "GK" ? ["saves", "passes", "pass_pct", "prog_passes", "touches", "clearances", "aerials"].indexOf(k) >= 0 : k !== "saves"; }); }
  var ROLE = {
    CB: ["tackles", "interceptions", "clearances", "aerials", "pass_pct", "prog_passes"],
    FB: ["tackles", "interceptions", "xa", "keyPasses", "prog_passes", "prog_carries", "dribbles"],
    CM: ["passes", "pass_pct", "prog_passes", "tackles", "interceptions", "xa", "xt_added_p90"],
    AM: ["xa", "keyPasses", "dribbles", "prog_carries", "npxg", "xt_added_p90", "g"],
    FW: ["g", "npxg", "shots", "sot", "xa", "aerials"]
  };

  /* ---------- pool + percentiles ---------- */
  function floor() {
    if (minsSel !== "auto") return +minsSel;
    var max = ALL.reduce(function (a, p) { return Math.max(a, p.mins || 0); }, 0);
    return Math.max(90, Math.min(900, Math.round(max * 0.3 / 10) * 10));
  }
  function build() {
    var P = (window.LL_PLAYERS || {})[season] || [];
    if (!Array.isArray(P)) P = Object.keys(P).map(function (k) { return P[k]; });
    ALL = P.filter(function (p) { return p.mins > 0 && p.team; }).map(function (p) {
      var code = ((TP && TP.teams[p.team] && TP.teams[p.team].ppos) || {})[p.name] || p.pos;
      return Object.assign({}, p, { code: code, grp: groupOf(code) });
    });
    var f = floor();
    POOL = ALL.filter(function (p) { return p.mins >= f && p.grp !== "?"; });
    // percentile of every pool player on every metric, within their own position group
    var by = {};
    POOL.forEach(function (p) { (by[p.grp] = by[p.grp] || []).push(p); });
    POOL.forEach(function (p) { p.pct = {}; });
    Object.keys(by).forEach(function (g) {
      var grp = by[g];
      MET.forEach(function (m) {
        var k = m[0], vals = grp.map(function (p) { return v(p, k); }).filter(function (x) { return x != null; }).sort(function (a, b) { return a - b; });
        if (!vals.length) return;
        grp.forEach(function (p) {
          var x = v(p, k); if (x == null) return;
          var below = 0, eq = 0;
          vals.forEach(function (y) { if (y < x) below++; else if (y === x) eq++; });
          var pc = (below + eq / 2) / vals.length * 100;
          p.pct[k] = Math.round(M[k].dir > 0 ? pc : 100 - pc);
        });
      });
    });
    document.getElementById("pcCount").textContent = (he() ? POOL.length + " שחקנים עם " + f + "+ דקות" : POOL.length + " players with " + f + "+ minutes");
    document.getElementById("pcList").innerHTML = POOL.slice().sort(function (a, b) { return a.name.localeCompare(b.name); })
      .map(function (p) { return "<option value='" + esc(p.name + " · " + p.team) + "'>"; }).join("");
  }
  function find(text) {
    if (!text) return null;
    var t = String(text).trim().toLowerCase();
    return POOL.filter(function (p) { return (p.name + " · " + p.team).toLowerCase() === t; })[0] ||
      POOL.filter(function (p) { return key(p).toLowerCase() === t; })[0] ||
      POOL.filter(function (p) { return p.name.toLowerCase() === t; })[0] ||
      POOL.filter(function (p) { return p.name.toLowerCase().indexOf(t) >= 0; })[0] || null;
  }
  function inGroup(p) { return group === "all" || p.grp === group; }

  /* ---------- 1 · scatter ---------- */
  var PRE = [
    ["fin", "Finishing", "גימור", "npxg", "g"], ["cre", "Creators", "יוצרים", "keyPasses", "xa"],
    ["prog", "Progressors", "מקדמים", "prog_passes", "prog_carries"], ["def", "Ball winners", "חוטפי כדור", "tackles", "interceptions"],
    ["drib", "Dribblers", "מדריבלים", "dribbles", "touches"]
  ];
  function renderScatter() {
    var list = POOL.filter(inGroup).filter(function (p) { return v(p, pcX) != null && v(p, pcY) != null; });
    var host = document.getElementById("pcScatter");
    if (!list.length) { host.innerHTML = "<div class='empty'>" + bi("No players match the filter", "אין שחקנים שמתאימים לסינון") + "</div>"; return; }
    var W = 980, H = 600, pl = 60, pr = 24, pt = 20, pb = 50;
    var xs = list.map(function (p) { return v(p, pcX); }), ys = list.map(function (p) { return v(p, pcY); });
    function rng(a) { var lo = Math.min.apply(null, a), hi = Math.max.apply(null, a), pad = (hi - lo) * 0.06 || 1; return [Math.max(0, lo - pad), hi + pad]; }
    var rx = rng(xs), ry = rng(ys);
    function X(x) { return pl + (x - rx[0]) / (rx[1] - rx[0]) * (W - pl - pr); }
    function Y(y) { return H - pb - (y - ry[0]) / (ry[1] - ry[0]) * (H - pt - pb); }
    function med(a) { var s = a.slice().sort(function (p, q) { return p - q; }); return s[Math.floor(s.length / 2)]; }
    var mx = med(xs), my = med(ys);
    var g = "<rect x='" + pl + "' y='" + pt + "' width='" + (W - pl - pr) + "' height='" + (H - pt - pb) + "' class='cmp-frame'/>" +
      "<line x1='" + X(mx) + "' y1='" + pt + "' x2='" + X(mx) + "' y2='" + (H - pb) + "' class='cmp-avg'/>" +
      "<line x1='" + pl + "' y1='" + Y(my) + "' x2='" + (W - pr) + "' y2='" + Y(my) + "' class='cmp-avg'/>";
    // name the standouts: furthest from the median on both axes (in rank terms)
    function rk(arr, x) { return arr.filter(function (y) { return y < x; }).length / arr.length; }
    var scored = list.map(function (p) { return { p: p, s: rk(xs, v(p, pcX)) + rk(ys, v(p, pcY)) }; }).sort(function (a, b) { return b.s - a.s; });
    var named = {}; scored.slice(0, 10).forEach(function (o) { named[key(o.p)] = 1; });
    if (cur) named[key(cur)] = 1;
    list.sort(function (a, b) { return (named[key(a)] ? 1 : 0) - (named[key(b)] ? 1 : 0); }).forEach(function (p) {
      var x = X(v(p, pcX)), y = Y(v(p, pcY)), on = cur && key(cur) === key(p), nm = named[key(p)];
      var tip = p.name + " (" + p.team + ", " + p.code + ") · " + M[pcX].en + " " + fmt(pcX, v(p, pcX)) + " · " + M[pcY].en + " " + fmt(pcY, v(p, pcY)) + " · " + p.mins + " min";
      g += "<g class='pc-dot" + (on ? " on" : "") + "' data-k='" + esc(key(p)) + "' data-tip='" + esc(tip) + "'><circle cx='" + x.toFixed(1) + "' cy='" + y.toFixed(1) + "' r='" + (on ? 7 : nm ? 5.5 : 4) +
        "' fill='" + GCOL[p.grp] + "'/>" + (nm || on ? "<text x='" + (x + 8).toFixed(1) + "' y='" + (y + 4).toFixed(1) + "' class='pc-name'>" + esc(p.name) + "</text>" : "") + "</g>";
    });
    g += "<text x='" + (W - pr) + "' y='" + (H - 14) + "' class='cmp-axlab end'>" + esc(lab(pcX)) + (M[pcX].p90 ? " / 90" : "") + " →</text>" +
      "<text transform='translate(18," + pt + ") rotate(-90)' class='cmp-axlab end'>" + esc(lab(pcY)) + (M[pcY].p90 ? " / 90" : "") + " →</text>" +
      "<text x='" + (X(mx) + 4) + "' y='" + (H - pb + 16) + "' class='cmp-lab'>" + (he() ? "חציון " : "median ") + fmt(pcX, mx) + "</text>" +
      "<text x='" + (pl - 6) + "' y='" + (Y(my) - 4) + "' class='cmp-lab end'>" + fmt(pcY, my) + "</text>";
    var legend = "<div class='tp-legend'>" + GROUPS.slice(1).map(function (gr) { return "<span><i style='background:" + GCOL[gr[0]] + "'></i>" + bi(gr[1], gr[2]) + "</span>"; }).join("") + "</div>";
    host.innerHTML = "<svg viewBox='0 0 " + W + " " + H + "' class='cmp-svg'>" + g + "</svg>" + legend;
    host.querySelectorAll(".pc-dot").forEach(function (el) {
      el.addEventListener("click", function () { select(find(el.getAttribute("data-k"))); document.getElementById("pcProfile").scrollIntoView({ behavior: "smooth", block: "start" }); });
    });
    document.querySelectorAll("#pcPresets .seg-btn").forEach(function (b) { b.classList.toggle("active", PRE.some(function (pr) { return pr[0] === b.getAttribute("data-p") && pr[3] === pcX && pr[4] === pcY; })); });
  }

  /* ---------- 2 · profile ---------- */
  function similar(p, n) {
    var ks = metricsFor(p.grp);
    return POOL.filter(function (q) { return q !== p && q.grp === p.grp; }).map(function (q) {
      var d = 0, c = 0;
      ks.forEach(function (k) { if (p.pct[k] != null && q.pct[k] != null) { d += Math.pow(p.pct[k] - q.pct[k], 2); c++; } });
      return { q: q, sim: c ? Math.max(0, 100 - Math.sqrt(d / c)) : 0 };
    }).sort(function (a, b) { return b.sim - a.sim; }).slice(0, n);
  }
  function pizza(p) {
    var ks = metricsFor(p.grp), n = ks.length, R = 120, cx = 260, cy = 168, step = 2 * Math.PI / n, g = "";
    [25, 50, 75, 100].forEach(function (r) { g += "<circle cx='" + cx + "' cy='" + cy + "' r='" + (r / 100 * R) + "' class='son-ring'/>"; });
    ks.forEach(function (k, i) {
      var pc = p.pct[k] == null ? 0 : p.pct[k], r = Math.max(3, pc / 100 * R), a0 = i * step - Math.PI / 2 + 0.025, a1 = (i + 1) * step - Math.PI / 2 - 0.025;
      function pt(a, rr) { return (cx + Math.cos(a) * rr).toFixed(1) + "," + (cy + Math.sin(a) * rr).toFixed(1); }
      g += "<path d='M" + cx + "," + cy + " L" + pt(a0, r) + " A" + r.toFixed(1) + "," + r.toFixed(1) + " 0 0 1 " + pt(a1, r) + " Z' fill='" + CCOL[M[k].c] + "' opacity='" + (0.35 + pc / 100 * 0.65).toFixed(2) +
        "' data-tip='" + esc(M[k].en + ": " + fmt(k, v(p, k)) + (M[k].p90 ? " / 90" : "") + " · percentile " + pc) + "'/>";
      var am = (a0 + a1) / 2, lx = cx + Math.cos(am) * (R + 16), ly = cy + Math.sin(am) * (R + 16);
      g += "<text x='" + lx.toFixed(1) + "' y='" + (ly + 3).toFixed(1) + "' class='pz-lab' text-anchor='" + (Math.cos(am) > 0.05 ? "start" : Math.cos(am) < -0.05 ? "end" : "middle") + "'>" + esc(lab(k)) + "</text>";
      if (pc >= 8) g += "<text x='" + (cx + Math.cos(am) * (r - 9)).toFixed(1) + "' y='" + (cy + Math.sin(am) * (r - 9) + 3).toFixed(1) + "' class='pz-val'>" + pc + "</text>";
    });
    return "<svg viewBox='0 0 520 340' class='pc-pizza'>" + g + "</svg>";
  }
  function renderProfile() {
    var host = document.getElementById("pcProfile");
    if (!cur) { host.innerHTML = "<div class='empty'>" + bi("Pick a player", "בחר שחקן") + "</div>"; return; }
    var p = cur, gname = (GROUPS.filter(function (g) { return g[0] === p.grp; })[0] || ["", p.grp, p.grp]);
    var peers = POOL.filter(function (q) { return q.grp === p.grp; }).length;
    var head = "<div class='pc-head'>" + (p.photo ? "<img class='pc-photo' src='" + esc(p.photo) + "' alt='' width='64' height='64'>" : "") +
      "<div><b class='pc-pname'>" + esc(p.name) + "</b><div class='pc-sub'>" + (crestUrl(p.team) ? "<img src='" + esc(crestUrl(p.team)) + "' width='16' height='16' alt=''> " : "") +
      esc(p.team) + " · " + esc(p.code) + " · " + bi(gname[1], gname[2]) + " · " + p.mins + (he() ? " דקות" : " min") + "</div>" +
      "<div class='pc-kpis'>" + [["g", p.g], ["a", p.a], ["xg", (p.xg || 0).toFixed(1)], ["xa", (p.xa || 0).toFixed(1)], ["rating", p.rating != null ? (+p.rating).toFixed(2) : "–"]]
        .map(function (k) { return "<span><b>" + k[1] + "</b>" + ({ g: he() ? "שערים" : "goals", a: he() ? "בישולים" : "assists", xg: "xG", xa: "xA", rating: he() ? "ציון" : "rating" })[k[0]] + "</span>"; }).join("") +
      "</div><div class='pc-note'>" + (he() ? "מול " + (peers - 1) + " שחקנים באותה עמדה" : "against " + (peers - 1) + " players in the same position") + "</div></div></div>";
    var legend = "<div class='tp-legend'>" + Object.keys(CAT).filter(function (c) { return metricsFor(p.grp).some(function (k) { return M[k].c === c; }); })
      .map(function (c) { return "<span><i style='background:" + CCOL[c] + "'></i>" + bi(CAT[c][0], CAT[c][1]) + "</span>"; }).join("") + "</div>";
    var sims = similar(p, 6).map(function (o) {
      return "<button class='pc-sim' data-k='" + esc(key(o.q)) + "'>" + (crestUrl(o.q.team) ? "<img src='" + esc(crestUrl(o.q.team)) + "' width='18' height='18' alt=''>" : "") +
        "<span><b>" + esc(o.q.name) + "</b><em>" + esc(o.q.team) + " · " + esc(o.q.code) + "</em></span><i>" + Math.round(o.sim) + "%</i></button>";
    }).join("");
    host.innerHTML = head + "<div class='pc-body'><div>" + pizza(p) + legend + "</div><div class='pc-sims'><div class='tp-h4'>" + bi("Most similar players", "השחקנים הכי דומים") + "</div>" + sims +
      "<p class='tp-note'>" + bi("Similarity = how close the two percentile profiles are (100 = identical).", "דמיון = כמה פרופילי האחוזונים קרובים (100 = זהים).") + "</p></div></div>";
    host.querySelectorAll(".pc-sim").forEach(function (b) { b.addEventListener("click", function () { select(find(b.getAttribute("data-k"))); }); });
  }

  /* ---------- 3 · player v player ---------- */
  function renderVs() {
    var host = document.getElementById("pcVs");
    if (!vsA || !vsB) { host.innerHTML = "<div class='empty'>" + bi("Pick two players", "בחר שני שחקנים") + "</div>"; return; }
    var ks = MET.map(function (m) { return m[0]; }).filter(function (k) { return k !== "saves" || (vsA.grp === "GK" && vsB.grp === "GK"); });
    var winsA = 0, winsB = 0, lastC = null, rows = "";
    ks.forEach(function (k) {
      if (M[k].c !== lastC) { lastC = M[k].c; rows += "<div class='vs-g'>" + bi(CAT[lastC][0], CAT[lastC][1]) + "</div>"; }
      var a = v(vsA, k), b = v(vsB, k), pa = vsA.pct[k] || 0, pb = vsB.pct[k] || 0;
      var tie = fmt(k, a) === fmt(k, b), wa = !tie && (a - b) * M[k].dir > 0, wb = !tie && (b - a) * M[k].dir > 0;
      if (wa) winsA++; if (wb) winsB++;
      rows += "<div class='vs-row'><span class='vs-v a" + (wa ? " win" : "") + "'>" + fmt(k, a) + "</span>" +
        "<div class='vs-bar a'><i style='width:" + pa + "%'" + (wa ? " class='win'" : "") + "></i></div>" +
        "<span class='vs-k' data-tip='" + esc(M[k].en + (M[k].p90 ? " per 90" : "") + " · percentiles " + pa + " v " + pb) + "'>" + bi(M[k].en, M[k].he) + "</span>" +
        "<div class='vs-bar b'><i style='width:" + pb + "%'" + (wb ? " class='win'" : "") + "></i></div>" +
        "<span class='vs-v b" + (wb ? " win" : "") + "'>" + fmt(k, b) + "</span></div>";
    });
    function side(p, w, cls) {
      return "<div class='vs-team" + cls + "'>" + (p.photo ? "<img src='" + esc(p.photo) + "' width='44' height='44' alt='' class='pc-photo sm'>" : "") +
        "<div class='pc-vsn'><b>" + esc(p.name) + "</b><span>" + esc(p.team) + " · " + esc(p.code) + " · " + p.mins + "′ · " + w + " " + (he() ? "מדדים ביתרון" : "metrics ahead") + "</span></div></div>";
    }
    host.innerHTML = "<div class='vs-head'>" + side(vsA, winsA, "") + "<div class='vs-mid'>" + bi("VS", "מול") + "</div>" + side(vsB, winsB, " b") + "</div><div class='vs-rows'>" + rows + "</div>";
  }

  /* ---------- 4 · best by position ---------- */
  function renderBest() {
    document.getElementById("pcBest").innerHTML = ["CB", "FB", "CM", "AM", "FW"].map(function (g) {
      var ks = ROLE[g], gname = GROUPS.filter(function (x) { return x[0] === g; })[0];
      var top = POOL.filter(function (p) { return p.grp === g; }).map(function (p) {
        var s = 0; ks.forEach(function (k) { s += p.pct[k] || 0; }); return { p: p, s: s / ks.length };
      }).sort(function (a, b) { return b.s - a.s; }).slice(0, 5);
      return "<div class='pc-best-col'><div class='pc-best-h' style='border-color:" + GCOL[g] + "'>" + bi(gname[1], gname[2]) +
        "<em>" + ks.map(function (k) { return esc(lab(k)); }).join(" · ") + "</em></div>" +
        top.map(function (o, i) {
          return "<button class='pc-sim' data-k='" + esc(key(o.p)) + "'><i class='pc-rank'>" + (i + 1) + "</i>" + (crestUrl(o.p.team) ? "<img src='" + esc(crestUrl(o.p.team)) + "' width='18' height='18' alt=''>" : "") +
            "<span><b>" + esc(o.p.name) + "</b><em>" + esc(o.p.team) + " · " + o.p.mins + "′</em></span><i>" + Math.round(o.s) + "</i></button>";
        }).join("") + "</div>";
    }).join("");
    document.querySelectorAll("#pcBest .pc-sim").forEach(function (b) {
      b.addEventListener("click", function () { select(find(b.getAttribute("data-k"))); document.getElementById("pcProfile").scrollIntoView({ behavior: "smooth", block: "start" }); });
    });
  }

  /* ---------- wiring ---------- */
  function select(p) {
    if (!p) return;
    cur = p;
    document.getElementById("pcFind").value = p.name + " · " + p.team;
    history.replaceState(null, "", "#" + season + "/" + encodeURIComponent(key(p)));
    renderProfile(); renderScatter();
  }
  function fillSelect(sel, val) {
    sel.innerHTML = Object.keys(CAT).map(function (c) {
      return "<optgroup label='" + esc(he() ? CAT[c][1] : CAT[c][0]) + "'>" + MET.filter(function (m) { return m[1] === c; })
        .map(function (m) { return "<option value='" + m[0] + "'" + (m[0] === val ? " selected" : "") + ">" + esc(he() ? m[3] : m[2]) + "</option>"; }).join("") + "</optgroup>";
    }).join("");
  }
  function renderAll(fromHash) {
    D = window.LL_DATA.seasons[season]; TP = window.LL_TEAMPAGE[season];
    if (!D) { document.getElementById("pcScatter").innerHTML = "<div class='empty'><b>Missing data for " + esc(season) + "</b></div>"; return; }
    build();
    document.getElementById("pcGroup").innerHTML = GROUPS.map(function (g) {
      return "<button class='seg-btn" + (g[0] === group ? " active" : "") + "' data-g='" + g[0] + "' data-he='" + esc(g[2]) + "'>" + esc(g[1]) + "</button>";
    }).join("");
    document.querySelectorAll("#pcGroup .seg-btn").forEach(function (b) { b.addEventListener("click", function () { group = b.getAttribute("data-g"); renderAll(); }); });
    var f = floor(), ms = document.getElementById("pcMins");
    ms.innerHTML = [["auto", (he() ? "אוטומטי (" : "Auto (") + f + ")"], ["450", "450"], ["900", "900"], ["1350", "1350"]]
      .map(function (o) { return "<option value='" + o[0] + "'" + (o[0] === minsSel ? " selected" : "") + ">" + o[1] + "</option>"; }).join("");
    fillSelect(document.getElementById("pcX"), pcX); fillSelect(document.getElementById("pcY"), pcY);
    document.getElementById("pcPresets").innerHTML = PRE.map(function (p) { return "<button class='seg-btn' data-p='" + p[0] + "' data-he='" + esc(p[2]) + "'>" + esc(p[1]) + "</button>"; }).join("");
    document.querySelectorAll("#pcPresets .seg-btn").forEach(function (b) {
      b.addEventListener("click", function () { var p = PRE.filter(function (x) { return x[0] === b.getAttribute("data-p"); })[0]; pcX = p[3]; pcY = p[4]; fillSelect(document.getElementById("pcX"), pcX); fillSelect(document.getElementById("pcY"), pcY); renderScatter(); });
    });
    // keep the chosen players across filter changes when they are still in the pool
    var h = location.hash.replace(/^#/, "").split("/"), hk = "";
    try { hk = decodeURIComponent(h.slice(1).join("/")); } catch (e) {}
    cur = (fromHash && hk && find(hk)) || (cur && find(key(cur))) || POOL.slice().sort(function (a, b) { return (b.g + b.a) - (a.g + a.a); })[0] || null;
    vsA = (vsA && find(key(vsA))) || cur;
    vsB = (vsB && find(key(vsB))) || (cur ? similar(cur, 1).map(function (o) { return o.q; })[0] : null);
    if (cur) document.getElementById("pcFind").value = cur.name + " · " + cur.team;
    if (vsA) document.getElementById("pcA").value = vsA.name + " · " + vsA.team;
    if (vsB) document.getElementById("pcB").value = vsB.name + " · " + vsB.team;
    renderScatter(); renderProfile(); renderVs(); renderBest();
    document.getElementById("pcBack").href = "index.html#" + encodeURIComponent(season) + "/players";
    document.getElementById("pcClubs").href = "compare.html#" + encodeURIComponent(season);
    if (cur) history.replaceState(null, "", "#" + season + "/" + encodeURIComponent(key(cur)));
    document.getElementById("footNote").textContent = "Player comparison · season " + season + " · " + POOL.length + " players · generated " + (IDX.generated || "");
  }
  function start() {
    var h = location.hash.replace(/^#/, "").split("/");
    season = IDX.seasons[h[0]] ? h[0] : IDX.defaultSeason;
    var ss = document.getElementById("seasonSel");
    ss.innerHTML = Object.keys(IDX.seasons).sort().map(function (s) { return '<option value="' + s + '"' + (s === season ? " selected" : "") + ">" + s.replace("-", "/") + "</option>"; }).join("");
    ss.addEventListener("change", function () { season = ss.value; cur = vsA = vsB = null; loadSeason(season, function () { renderAll(); }); });
    document.getElementById("pcMins").addEventListener("change", function (e) { minsSel = e.target.value; renderAll(); });
    document.getElementById("pcX").addEventListener("change", function (e) { pcX = e.target.value; renderScatter(); });
    document.getElementById("pcY").addEventListener("change", function (e) { pcY = e.target.value; renderScatter(); });
    document.getElementById("pcFind").addEventListener("change", function (e) { select(find(e.target.value)); });
    document.getElementById("pcA").addEventListener("change", function (e) { var p = find(e.target.value); if (p) { vsA = p; renderVs(); } });
    document.getElementById("pcB").addEventListener("change", function (e) { var p = find(e.target.value); if (p) { vsB = p; renderVs(); } });
    document.getElementById("pcCopy").addEventListener("click", function () {
      if (navigator.clipboard) navigator.clipboard.writeText(location.href);
      var b = document.getElementById("pcCopy"); b.textContent = he() ? "הועתק" : "Copied"; setTimeout(function () { b.textContent = he() ? "העתק קישור" : "Copy link"; }, 1400);
    });
    document.addEventListener("pointermove", function (e) {
      var t = e.target && e.target.closest && e.target.closest("[data-tip]");
      if (t) { tooltip.textContent = t.getAttribute("data-tip"); tooltip.style.opacity = "1"; tooltip.style.left = (e.clientX + 14) + "px"; tooltip.style.top = (e.clientY + 14) + "px"; }
      else tooltip.style.opacity = "0";
    });
    new MutationObserver(function () { if (D) renderAll(); }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-site-lang"] });
    window.addEventListener("hashchange", function () {
      var h = location.hash.replace(/^#/, "").split("/"), hk = "";
      try { hk = decodeURIComponent(h.slice(1).join("/")); } catch (e) {}
      if (IDX.seasons[h[0]] && h[0] !== season) { season = h[0]; ss.value = season; cur = vsA = vsB = null; loadSeason(season, function () { renderAll(true); }); return; }
      if (hk && (!cur || hk !== key(cur))) { var p = find(hk); if (p) select(p); }
    });
    loadSeason(season, function () { renderAll(true); });
  }
  start();
})();
