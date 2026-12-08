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
  var season, D, TP, ALL = [], POOL = [], group = "all", minsSel = "auto", pcX = "npxg", pcY = "xa", cur = null, vsA = null, vsB = null, vsScale = "auto", simScope = "pos", boardK = null, boardScope = "pos";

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
  function crestUrl(t) {
    if (D && D.crests && D.crests[t]) return D.crests[t];
    var S = window.LL_DATA.seasons;   // clubs from other seasons (relegated / promoted) once those bundles are loaded
    for (var s in S) if (S[s] && S[s].crests && S[s].crests[t]) return S[s].crests[t];
    var A = window.LL_PSEASONS && window.LL_PSEASONS.seasons;
    for (var s2 in A || {}) if (A[s2].crests && A[s2].crests[t]) return A[s2].crests[t];
    return "";
  }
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
    // FWL / FWR are WhoScored's wide forwards in a 4-3-3: wingers, not strikers
    if (/^(AM[LCR]|ML|MR|FWL|FWR)$/.test(code)) return "AM";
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
    ["saves", "keep", "Saves", "הצלות", 1, 1, 2],
    ["gk_prev", "keep", "Goals prevented", "שערים שנמנעו", 1, 1, 2], ["save_pct", "keep", "Save %", "אחוז הצלות", 0, 1, 0]
  ];
  // keeper metrics derived from the scrape: goals prevented = xGOT faced − goals conceded; save % = saves / shots on target faced
  var DER = {
    gk_prev: function (p) { return p.grp === "GK" && p.gk_goals_prevented != null ? p.gk_goals_prevented : null; },
    save_pct: function (p) { var n = (p.saves || 0) + (p.gk_goals_conceded || 0); return p.grp === "GK" && n > 0 ? p.saves / n * 100 : null; }
  };
  var M = {}; MET.forEach(function (m) { M[m[0]] = { k: m[0], c: m[1], en: m[2], he: m[3], p90: !!m[4], dir: m[5], dp: m[6] }; });
  function lab(k) { return he() ? M[k].he : M[k].en; }
  function v(p, k) {
    var raw = DER[k] ? DER[k](p) : p[k];
    if (raw == null) return null;
    return M[k].p90 ? raw / p.mins * 90 : raw;
  }
  function fmt(k, x) { return x == null ? "–" : x.toFixed(M[k].dp); }
  // metrics shown for a player: keepers get saves, outfielders don't
  function metricsFor(g) { return MET.map(function (m) { return m[0]; }).filter(function (k) { return g === "GK" ? ["gk_prev", "save_pct", "saves", "passes", "pass_pct", "prog_passes", "touches", "clearances", "aerials"].indexOf(k) >= 0 : M[k].c !== "keep"; }); }
  var ROLE = {
    CB: ["tackles", "interceptions", "clearances", "aerials", "pass_pct", "prog_passes"],
    FB: ["tackles", "interceptions", "xa", "keyPasses", "prog_passes", "prog_carries", "dribbles"],
    CM: ["passes", "pass_pct", "prog_passes", "tackles", "interceptions", "xa", "xt_added_p90"],
    AM: ["xa", "keyPasses", "dribbles", "prog_carries", "npxg", "xt_added_p90", "g"],
    FW: ["g", "npxg", "shots", "sot", "xa", "aerials"],
    GK: ["gk_prev", "save_pct", "saves", "pass_pct"]
  };

  /* ---------- pool + percentiles ---------- */
  function floorFor(all) {
    if (minsSel !== "auto") return +minsSel;
    var max = all.reduce(function (a, p) { return Math.max(a, p.mins || 0); }, 0);
    return Math.max(90, Math.min(900, Math.round(max * 0.3 / 10) * 10));
  }
  function floor() { return floorFor(ALL); }
  // the player pool of any loaded season: position group from team_pages ppos, minutes floor, and percentiles
  // within the group (pct) and against every outfield player (pctAll). Cached per season + minutes setting.
  var POOLS = {};
  function poolFor(s) {
    var ck = s + "|" + minsSel;
    if (POOLS[ck]) return POOLS[ck];
    var P = (window.LL_PLAYERS || {})[s], tp = window.LL_TEAMPAGE[s];
    if (!P && window.LL_PSEASONS && window.LL_PSEASONS.seasons[s]) {
      // data/players_all.js: rows of PA_FIELDS, `pos` already resolved from team_pages ppos
      var F = window.LL_PSEASONS.fields;
      P = window.LL_PSEASONS.seasons[s].rows.map(function (r) { var o = {}; F.forEach(function (f, i) { o[f] = r[i]; }); return o; });
      tp = null;
    }
    P = P || [];
    if (!Array.isArray(P)) P = Object.keys(P).map(function (k) { return P[k]; });
    var all = P.filter(function (p) { return p.mins > 0 && p.team; }).map(function (p) {
      var code = ((tp && tp.teams[p.team] && tp.teams[p.team].ppos) || {})[p.name] || p.pos;
      return Object.assign({}, p, { code: code, grp: groupOf(code), season: s });
    });
    var f = floorFor(all), pool = all.filter(function (p) { return p.mins >= f && p.grp !== "?"; });
    var by = {};
    pool.forEach(function (p) { (by[p.grp] = by[p.grp] || []).push(p); p.pct = {}; p.pctAll = {}; });
    rank(pool.filter(function (p) { return p.grp !== "GK"; }), "pctAll", pool);
    Object.keys(by).forEach(function (g) { rank(by[g], "pct", by[g]); });
    return (POOLS[ck] = { all: all, pool: pool, f: f, by: by });
  }
  function rank(ref, field, targets) {
    MET.forEach(function (m) {
      var k = m[0], vals = ref.map(function (p) { return v(p, k); }).filter(function (x) { return x != null; }).sort(function (a, b) { return a - b; });
      if (!vals.length) return;
      targets.forEach(function (p) { var x = v(p, k); if (x != null) p[field][k] = pctIn(x, k, vals); });
    });
  }
  function pctIn(x, k, vals) {
    var below = 0, eq = 0;
    vals.forEach(function (y) { if (y < x) below++; else if (y === x) eq++; });
    var pc = (below + eq / 2) / vals.length * 100;
    return Math.round(Math.min(100, Math.max(0, M[k].dir > 0 ? pc : 100 - pc)));
  }
  function build() {
    var r = poolFor(season), f = r.f;
    ALL = r.all; POOL = r.pool;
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

  // name labels go right of the dot, or left / above / below when that spot is taken; null = no free spot
  function placer(W, pl, pr) {
    var boxes = [];
    return function (cx, cy, txt) {
      var w = txt.length * 7.2 + 4, opts = [[8, 4, "start"], [-8, 4, "end"], [8, -10, "start"], [8, 16, "start"], [-8, -10, "end"], [-8, 16, "end"]];
      for (var i = 0; i < opts.length; i++) {
        var o = opts[i], x0 = o[2] === "start" ? cx + o[0] : cx + o[0] - w, b = [x0, cy + o[1] - 11, x0 + w, cy + o[1] + 3];
        if (b[2] > W - pr || b[0] < pl) continue;
        if (!boxes.some(function (q) { return b[0] < q[2] && b[2] > q[0] && b[1] < q[3] && b[3] > q[1]; })) { boxes.push(b); return { x: cx + o[0], y: cy + o[1], a: o[2] }; }
      }
      return null;
    };
  }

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
    // the selected player claims a label spot first, then the standouts by rank; dots are drawn named-last
    var place = placer(W, pl, pr), spot = {};
    scored.map(function (o) { return o.p; }).sort(function (a, b) { return (cur && key(b) === key(cur) ? 1 : 0) - (cur && key(a) === key(cur) ? 1 : 0); })
      .forEach(function (p) { if (named[key(p)]) spot[key(p)] = place(X(v(p, pcX)), Y(v(p, pcY)), p.name.toUpperCase()); });
    list.sort(function (a, b) { return (named[key(a)] ? 1 : 0) - (named[key(b)] ? 1 : 0); }).forEach(function (p) {
      var x = X(v(p, pcX)), y = Y(v(p, pcY)), on = cur && key(cur) === key(p), nm = named[key(p)], sp = spot[key(p)];
      var tip = p.name + " (" + p.team + ", " + p.code + ") · " + M[pcX].en + " " + fmt(pcX, v(p, pcX)) + " · " + M[pcY].en + " " + fmt(pcY, v(p, pcY)) + " · " + p.mins + " min";
      g += "<g class='pc-dot" + (on ? " on" : "") + "' data-k='" + esc(key(p)) + "' data-tip='" + esc(tip) + "'><circle cx='" + x.toFixed(1) + "' cy='" + y.toFixed(1) + "' r='" + (on ? 7 : nm ? 5.5 : 4) +
        "' fill='" + GCOL[p.grp] + "'/>" + (sp ? "<text x='" + sp.x.toFixed(1) + "' y='" + sp.y.toFixed(1) + "' text-anchor='" + sp.a + "' class='pc-name'>" + esc(p.name) + "</text>" : "") + "</g>";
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
  function similar(p, n, any) {
    any = any && p.grp !== "GK";
    var ks = metricsFor(p.grp), f = any ? "pctAll" : "pct";
    return POOL.filter(function (q) { return q !== p && (any ? q.grp !== "GK" && q.grp !== p.grp : q.grp === p.grp); }).map(function (q) {
      var d = 0, c = 0;
      ks.forEach(function (k) { if (p[f][k] != null && q[f][k] != null) { d += Math.pow(p[f][k] - q[f][k], 2); c++; } });
      return { q: q, sim: c ? Math.max(0, 100 - Math.sqrt(d / c)) : 0 };
    }).sort(function (a, b) { return b.sim - a.sim; }).slice(0, n);
  }
  // lower-is-better metrics are named by what a long wedge means
  var PZ_LAB = { fouls: ["Rarely fouls", "מעט עבירות"], dispossessed: ["Ball security", "שמירה על הכדור"] };
  function pizza(p) {
    // ring layout: wedges start at an inner hole (so short wedges stay readable), sit on a grey 100% track,
    // and labels follow the circle (flipped on the lower half so they read upright)
    var ks = metricsFor(p.grp), n = ks.length, R = 168, r0 = 48, W = 560, H = 440, cx = W / 2, cy = H / 2, step = 2 * Math.PI / n, gap = 0.012, g = "", labs = [], LH = 14;
    function P(a, rr) { return (cx + Math.cos(a) * rr).toFixed(1) + "," + (cy + Math.sin(a) * rr).toFixed(1); }
    function sector(a0, a1, ri, ro) {
      return "M" + P(a0, ri) + " L" + P(a0, ro) + " A" + ro + "," + ro + " 0 0 1 " + P(a1, ro) + " L" + P(a1, ri) + " A" + ri + "," + ri + " 0 0 0 " + P(a0, ri) + " Z";
    }
    function wrap(t) {
      if (t.length <= 11 || t.indexOf(" ") < 0) return [t];
      var mid = t.length / 2, best = -1;
      for (var q = 0; q < t.length; q++) if (t[q] === " " && (best < 0 || Math.abs(q - mid) < Math.abs(best - mid))) best = q;
      return [t.slice(0, best), t.slice(best + 1)];
    }
    var rr = function (pc) { return r0 + (R - r0) * pc / 100; };
    ks.forEach(function (k, i) {
      var a0 = i * step - Math.PI / 2 + gap, a1 = (i + 1) * step - Math.PI / 2 - gap, am = (a0 + a1) / 2;
      var pc = p.pct[k] == null ? null : p.pct[k], col = CCOL[M[k].c];
      var tip = esc(lab(k) + ": " + (pc == null ? "–" : fmt(k, v(p, k)) + (M[k].p90 ? " / 90" : "") + " · " + (he() ? "אחוזון " : "percentile ") + pc) + (he() ? " · לחיצה: המובילים במדד" : " · click for the top players"));
      g += "<path class='pz-track' data-k='" + k + "' d='" + sector(a0, a1, r0, R) + "' data-tip='" + tip + "'/>";
      if (pc != null) g += "<path class='pz-wedge' data-k='" + k + "' d='" + sector(a0, a1, r0, Math.max(r0 + 3, rr(pc))) + "' fill='" + col + "' data-tip='" + tip + "'/>";
      // value: inside the wedge end when there is room, else just past it in the wedge colour
      if (pc != null) {
        // long wedge: number inside its end; short wedge: a badge in the wedge colour sitting on its end, so it stays attached
        var inside = rr(pc) - r0 >= 34;
        if (inside) {
          var rv = rr(pc) - 13;
          g += "<text x='" + (cx + Math.cos(am) * rv).toFixed(1) + "' y='" + (cy + Math.sin(am) * rv).toFixed(1) + "' class='pz-val'>" + pc + "</text>";
        } else {
          var rb = Math.max(rr(pc), r0 + 13), bx = cx + Math.cos(am) * rb, by = cy + Math.sin(am) * rb;
          g += "<circle cx='" + bx.toFixed(1) + "' cy='" + by.toFixed(1) + "' r='9.5' class='pz-badge' fill='" + col + "'/>" +
            "<text x='" + bx.toFixed(1) + "' y='" + by.toFixed(1) + "' class='pz-val'>" + pc + "</text>";
        }
      }
      var lt = PZ_LAB[k] ? (he() ? PZ_LAB[k][1] : PZ_LAB[k][0]) : lab(k);
      labs.push({ k: k, lines: k === "npxg" ? [lt] : wrap(lt), am: am, right: Math.cos(am) >= 0 });   // "Non-penalty xG" stays on one line
    });
    // rings at 50 and 100 on top of the wedges, centre hole
    g += "<circle cx='" + cx + "' cy='" + cy + "' r='" + rr(50) + "' class='pz-ring mid'/><circle cx='" + cx + "' cy='" + cy + "' r='" + R + "' class='pz-ring'/>";
    g += "<circle cx='" + cx + "' cy='" + cy + "' r='" + (r0 - 3) + "' class='pz-hole'/>";
    // horizontal labels: anchored away from the ring, then spread apart per side so two never overlap
    [true, false].forEach(function (side) {
      var L = labs.filter(function (o) { return o.right === side; });
      L.forEach(function (o) { o.h = o.lines.length * LH; o.y = cy + Math.sin(o.am) * (R + 16); o.x = cx + Math.cos(o.am) * (R + 12); });
      L.sort(function (u, w) { return u.y - w.y; });
      for (var it = 0; it < 4; it++) {
        for (var q = 1; q < L.length; q++) { var d = L[q - 1].y + (L[q - 1].h + L[q].h) / 2 + 3; if (L[q].y < d) L[q].y = d; }
        for (q = L.length - 2; q >= 0; q--) { var u2 = L[q + 1].y - (L[q + 1].h + L[q].h) / 2 - 3; if (L[q].y > u2) L[q].y = u2; }
      }
      L.forEach(function (o) {
        o.lines.forEach(function (t, li) {
          g += "<text x='" + o.x.toFixed(1) + "' y='" + (o.y + (li - (o.lines.length - 1) / 2) * LH).toFixed(1) + "' class='pz-lab' data-k='" + o.k + "' text-anchor='" + (side ? "start" : "end") + "'>" + esc(t) + "</text>";
        });
      });
    });
    return "<svg viewBox='0 0 " + W + " " + H + "' class='pc-pizza' role='img' aria-label='" + esc(p.name) + "'>" + g + "</svg>";
  }
  var SMALL = 900;   // minutes under which a profile is flagged as a small sample
  function kpis(p) {
    var rt = ["rating", p.rating != null ? (+p.rating).toFixed(2) : "–", "WhoScored rating", "ציון WhoScored", "Average WhoScored match rating (0-10), not FotMob's", "ממוצע ציוני המשחק של WhoScored (0-10), לא של FotMob"];
    var L = p.grp === "GK"
      ? [["gp", (p.gk_goals_prevented >= 0 ? "+" : "") + (p.gk_goals_prevented || 0).toFixed(1), "goals prevented", "שערים שנמנעו", "xG on target faced minus goals conceded", "xG למסגרת שספג פחות שערים שספג"],
         ["sv", v(p, "save_pct") == null ? "–" : v(p, "save_pct").toFixed(0) + "%", "saves", "הצלות", (p.saves || 0) + " saves from " + ((p.saves || 0) + (p.gk_goals_conceded || 0)) + " shots on target", ""],
         ["ga", p.gk_goals_conceded || 0, "conceded", "ספג", "", ""], rt]
      : [["g", p.g, "goals", "שערים", "", ""], ["a", p.a, "assists", "בישולים", "", ""], ["xg", (p.xg || 0).toFixed(1), "xG", "xG", "", ""], ["xa", (p.xa || 0).toFixed(1), "xA", "xA", "", ""], rt];
    return L.map(function (k) { return "<span" + (k[4] ? " data-tip='" + esc(he() && k[5] ? k[5] : k[4]) + "'" : "") + "><b>" + k[1] + "</b>" + esc(he() ? k[3] : k[2]) + "</span>"; }).join("");
  }
  function renderProfile() {
    var host = document.getElementById("pcProfile");
    if (!cur) { host.innerHTML = "<div class='empty'>" + bi("Pick a player", "בחר שחקן") + "</div>"; return; }
    var p = cur, gname = (GROUPS.filter(function (g) { return g[0] === p.grp; })[0] || ["", p.grp, p.grp]);
    var peers = POOL.filter(function (q) { return q.grp === p.grp; }).length;
    var head = "<div class='pc-head'>" + (p.photo ? "<img class='pc-photo' src='" + esc(p.photo) + "' alt='' width='64' height='64'>" : "") +
      "<div><b class='pc-pname'>" + esc(p.name) + "</b><div class='pc-sub'>" + (crestUrl(p.team) ? "<img src='" + esc(crestUrl(p.team)) + "' width='16' height='16' alt=''> " : "") +
      esc(p.team) + " · " + esc(p.code) + " · " + bi(gname[1], gname[2]) + " · " + p.mins + (he() ? " דקות" : " min") + "</div>" +
      "<div class='pc-kpis'>" + kpis(p) + "</div><div class='pc-note'>" + (he() ? "מול " + (peers - 1) + " שחקנים באותה עמדה" : "against " + (peers - 1) + " players in the same position") +
      (p.mins < SMALL ? " <span class='pc-small' data-tip='" + esc(he() ? "פחות מ־" + SMALL + " דקות: כל משחק מזיז את האחוזונים" : "Under " + SMALL + " minutes: one game can move these percentiles a lot") + "'>" +
        bi("Small sample · " + p.mins + " min", "מדגם קטן · " + p.mins + " דקות") + "</span>" : "") + "</div></div>" +
      "<button class='seg-btn pc-export' id='pcExport'>" + bi("Download image", "הורדת תמונה") + "</button></div>";
    var legend = "<div class='tp-legend'>" + Object.keys(CAT).filter(function (c) { return metricsFor(p.grp).some(function (k) { return M[k].c === c; }); })
      .map(function (c) { return "<span><i style='background:" + CCOL[c] + "'></i>" + bi(CAT[c][0], CAT[c][1]) + "</span>"; }).join("") + "</div>";
    var anyOk = p.grp !== "GK", scope = anyOk ? simScope : "pos";
    var scopeBtns = anyOk ? "<div class='seg pc-scope' role='group'>" + [["pos", "Same position", "אותה עמדה"], ["any", "Other positions", "עמדות אחרות"]].map(function (o) {
      return "<button class='seg-btn" + (scope === o[0] ? " active" : "") + "' data-s='" + o[0] + "'>" + bi(o[1], o[2]) + "</button>"; }).join("") + "</div>" : "";
    var sims = similar(p, 6, scope === "any").map(function (o) {
      return "<button class='pc-sim' data-k='" + esc(key(o.q)) + "'>" + (crestUrl(o.q.team) ? "<img src='" + esc(crestUrl(o.q.team)) + "' width='18' height='18' alt=''>" : "") +
        "<span><b>" + esc(o.q.name) + "</b><em>" + esc(o.q.team) + " · " + esc(o.q.code) + (scope === "any" ? " · " + grpName(o.q.grp) : "") + "</em></span><i>" + Math.round(o.sim) + "%</i></button>";
    }).join("");
    host.innerHTML = head + "<div class='pc-body'><div>" + pizza(p) + legend + "</div><div class='pc-sims'><div class='tp-h4'>" + bi("Most similar players", "השחקנים הכי דומים") + "</div>" + scopeBtns + sims +
      "<p class='tp-note'>" + (scope === "any"
        ? bi("Players from other positions with the closest profile, with every outfield player as the yardstick: a full-back who plays like a midfielder, a midfielder who defends like a centre-back.",
             "שחקנים מעמדות אחרות עם הפרופיל הכי קרוב, כשכל שחקני השדה הם קנה המידה: מגן שמשחק כמו קשר, קשר שמגן כמו בלם.")
        : bi("Similarity = how close the two percentile profiles are (100 = identical).", "דמיון = כמה פרופילי האחוזונים קרובים (100 = זהים).")) + "</p></div></div>" +
      "<div class='pc-board' id='pcBoard'>" + (boardK ? "" : "<p class='pc-hint'>" + bi("Click any wedge or stat name to see the league's top players in it.", "לחיצה על פלח או על שם מדד מציגה את השחקנים המובילים בליגה במדד הזה.") + "</p>") + "</div>" +
      "<div class='pc-extra' id='pcExtra'></div>";
    host.querySelectorAll(".pc-sim").forEach(function (b) { b.addEventListener("click", function () { select(find(b.getAttribute("data-k"))); }); });
    host.querySelectorAll(".pc-scope .seg-btn").forEach(function (b) { b.addEventListener("click", function () { simScope = b.getAttribute("data-s"); renderProfile(); }); });
    host.querySelector(".pc-pizza").addEventListener("click", function (e) {
      var t = e.target.closest("[data-k]"); if (!t) return;
      boardK = t.getAttribute("data-k"); renderBoard(true);
    });
    if (boardK) renderBoard(false);
    document.getElementById("pcExport").addEventListener("click", exportProfile);
    renderExtra();
  }

  /* ---------- profile extras: where they play, passing partners, form (player_pages/<season>.js, on demand) ---------- */
  var ppLoading = {};
  function renderExtra() {
    var host = document.getElementById("pcExtra"); if (!host || !cur) return;
    var PP = (window.LL_PLAYERPAGE || {})[season];
    if (!PP) {
      host.innerHTML = "<div class='empty'>" + bi("Loading match data…", "טוען נתוני משחקים…") + "</div>";
      if (!ppLoading[season]) { ppLoading[season] = 1; var s0 = season; load("player_pages/" + encodeURIComponent(s0) + ".js", function () { if (s0 === season) renderExtra(); }); }
      return;
    }
    var r = PP[key(cur)];
    if (!r) { host.innerHTML = ""; return; }
    host.innerHTML = "<div class='pc-x3'><div class='pc-xcard'><div class='tp-h4'>" + bi("Where they play", "איפה הוא משחק") + "</div>" + heatSvg(r.h) +
      "<p class='tp-note'>" + bi("Every touch this season, attacking left to right.", "כל הנגיעות העונה, בהתקפה משמאל לימין.") + "</p></div>" +
      "<div class='pc-xcard'><div class='tp-h4'>" + bi("Passing partners", "שותפי מסירה") + "</div>" + partners(r) + "</div></div>" +
      "<div class='pc-xcard'><div class='tp-h4'>" + bi("Form, match by match", "כושר, משחק אחר משחק") + "</div>" + formSvg(r.f) + "</div>";
    host.querySelectorAll(".pc-pp[data-k]").forEach(function (b) { b.addEventListener("click", function () { var q = find(b.getAttribute("data-k")); if (q) select(q); }); });
    host.querySelectorAll(".pc-fm[data-id]").forEach(function (b) { b.addEventListener("click", function () { location.href = "match.html#" + b.getAttribute("data-id"); }); });
  }
  function heatSvg(h) {
    var W = 420, H = 272, GX = 12, GY = 8, cw = W / GX, ch = H / GY, g = "";
    // scale to the 95th percentile cell, so corner-flag touches (set-piece takers) don't wash out the rest
    var nz = h.filter(function (n) { return n > 0; }).sort(function (x, y) { return x - y; }), mx = nz.length ? nz[Math.floor((nz.length - 1) * 0.95)] : 1;
    h.forEach(function (n, i) {
      if (!n) return;
      var a = Math.pow(Math.min(1, n / mx), 1.3);
      g += "<rect x='" + ((i % GX) * cw).toFixed(1) + "' y='" + (Math.floor(i / GX) * ch).toFixed(1) + "' width='" + cw.toFixed(1) + "' height='" + ch.toFixed(1) + "' fill='#d7ff3a' fill-opacity='" + (a * 0.9).toFixed(2) + "'/>";
    });
    var L = "class='pc-pitch'";
    g += "<rect x='1' y='1' width='" + (W - 2) + "' height='" + (H - 2) + "' " + L + "/><line x1='" + W / 2 + "' y1='1' x2='" + W / 2 + "' y2='" + (H - 1) + "' " + L + "/>" +
      "<circle cx='" + W / 2 + "' cy='" + H / 2 + "' r='" + (H * 0.134) + "' " + L + "/>" +
      "<rect x='1' y='" + (H * 0.21) + "' width='" + (W * 0.157) + "' height='" + (H * 0.58) + "' " + L + "/><rect x='" + (W - 1 - W * 0.157) + "' y='" + (H * 0.21) + "' width='" + (W * 0.157) + "' height='" + (H * 0.58) + "' " + L + "/>" +
      "<rect x='1' y='" + (H * 0.37) + "' width='" + (W * 0.052) + "' height='" + (H * 0.26) + "' " + L + "/><rect x='" + (W - 1 - W * 0.052) + "' y='" + (H * 0.37) + "' width='" + (W * 0.052) + "' height='" + (H * 0.26) + "' " + L + "/>";
    // WhoScored y runs bottom-up (y 100 = attacking left), so flip it to draw the pitch as seen from the main stand
    return "<svg viewBox='0 0 " + W + " " + H + "' class='pc-heat'><g transform='translate(0," + H + ") scale(1,-1)'>" + g + "</g></svg>";
  }
  function partners(r) {
    function col(list, title, he2) {
      var mx = Math.max.apply(null, list.map(function (x) { return x[1]; }).concat([1]));
      return "<div><div class='pc-pph'>" + bi(title, he2) + "</div>" + (list.length ? list.map(function (x) {
        var k = cur.team + " @@ " + x[0], q = find(k), same = q && q.team === cur.team;
        return "<button class='pc-pp'" + (same ? " data-k='" + esc(k) + "'" : " disabled") + "><span>" + esc(x[0]) + "</span><i><em style='background:#9fd0ff;width:" + (x[1] / mx * 100).toFixed(1) + "%'></em></i><b>" + x[1] + "</b></button>";
      }).join("") : "<p class='tp-note'>–</p>") + "</div>";
    }
    return "<div class='pc-pp2'>" + col(r.to, "Passes to", "מוסר ל־") + col(r.fr, "Receives from", "מקבל מ־") + "</div>" +
      "<p class='tp-note'>" + bi("Completed passes this season.", "מסירות מוצלחות העונה.") + "</p>";
  }
  // one column per appearance: bar = WhoScored rating, dot = xG + xA; colour of the strip under it = result
  function formSvg(F) {
    if (!F || !F.length) return "<p class='tp-note'>–</p>";
    var W = 980, H = 220, pl = 34, pr = 40, pt = 14, pb = 40, n = F.length, cw = (W - pl - pr) / n;
    var mxx = Math.max(1, Math.max.apply(null, F.map(function (m) { return m[9] + m[10]; })));
    function Yr(r) { return H - pb - (Math.max(5, Math.min(10, r)) - 5) / 5 * (H - pt - pb); }
    function Yx(x) { return H - pb - x / mxx * (H - pt - pb); }
    var g = "";
    [6, 7, 8, 9].forEach(function (t) { g += "<line x1='" + pl + "' x2='" + (W - pr) + "' y1='" + Yr(t) + "' y2='" + Yr(t) + "' class='cmp-grid'/><text x='" + (pl - 6) + "' y='" + (Yr(t) + 4) + "' class='cmp-lab end'>" + t + "</text>"; });
    g += "<text x='" + (W - pr + 6) + "' y='" + (Yx(mxx) + 4) + "' class='cmp-lab'>" + mxx.toFixed(1) + "</text><text x='" + (W - pr + 6) + "' y='" + (Yx(0) + 4) + "' class='cmp-lab'>0</text>";
    var pts = [], R5 = [], sum = 0, RES = { w: "#d7ff3a", d: "#8a8f99", l: "#ff2a4d" };
    F.forEach(function (m, i) {
      var x = pl + i * cw, rt = m[6], gf = m[11], ga = m[12], res = gf == null ? "" : gf > ga ? "w" : gf < ga ? "l" : "d";
      sum += rt || 0; R5.push(rt);
      var tip = m[1] + " · " + (m[3] ? "v " : "@ ") + m[2] + (gf == null ? "" : " " + gf + "-" + ga) + " · " + m[5] + "′" + (m[4] ? "" : " (sub)") + " · rating " + (rt == null ? "–" : rt.toFixed(1)) +
        " · " + m[7] + "g " + m[8] + "a · xG " + m[9].toFixed(2) + " xA " + m[10].toFixed(2);
      g += "<g class='pc-fm' data-id='" + esc(m[0]) + "' data-tip='" + esc(tip) + "'><rect x='" + x.toFixed(1) + "' y='" + pt + "' width='" + cw.toFixed(1) + "' height='" + (H - pt - pb + 12) + "' class='pc-fmhit'/>" +
        (rt != null ? "<rect x='" + (x + cw * 0.18).toFixed(1) + "' y='" + Yr(rt).toFixed(1) + "' width='" + (cw * 0.64).toFixed(1) + "' height='" + (H - pb - Yr(rt)).toFixed(1) + "' fill='#9fd0ff' fill-opacity='" + (m[4] ? 0.8 : 0.35) + "'/>" : "") +
        "<rect x='" + (x + cw * 0.18).toFixed(1) + "' y='" + (H - pb + 4) + "' width='" + (cw * 0.64).toFixed(1) + "' height='5' fill='" + RES[res || "d"] + "'/>" +
        (m[7] ? "<text x='" + (x + cw / 2).toFixed(1) + "' y='" + (H - pb + 22) + "' class='cmp-lab mid pc-fg'>" + (m[7] > 1 ? m[7] + "⚽" : "⚽") + "</text>" : "") + "</g>";
      pts.push((x + cw / 2).toFixed(1) + "," + Yx(m[9] + m[10]).toFixed(1));
    });
    // rolling 5-match rating
    var roll = [];
    F.forEach(function (m, i) {
      var w = F.slice(Math.max(0, i - 4), i + 1).map(function (q) { return q[6]; }).filter(function (q) { return q != null; });
      if (w.length) roll.push((pl + i * cw + cw / 2).toFixed(1) + "," + Yr(w.reduce(function (a, b) { return a + b; }, 0) / w.length).toFixed(1));
    });
    g += "<polyline points='" + roll.join(" ") + "' class='pc-fmroll' stroke='#d7ff3a'/><polyline points='" + pts.join(" ") + "' class='pc-fmx'/>" +
      pts.map(function (q) { var c = q.split(","); return "<circle cx='" + c[0] + "' cy='" + c[1] + "' r='2.6' class='pc-fmdot'/>"; }).join("");
    var rated = F.filter(function (m) { return m[6] != null; });
    return "<svg viewBox='0 0 " + W + " " + H + "' class='cmp-svg pc-form'>" + g + "</svg>" +
      "<div class='tp-legend'><span><i style='background:#9fd0ff'></i>" + bi("WhoScored rating (left axis; faded = came off the bench)", "ציון WhoScored (ציר שמאלי; חיוור = נכנס מהספסל)") + "</span>" +
      "<span><i style='background:#d7ff3a'></i>" + bi("rolling 5-match rating", "ממוצע נע של 5 משחקים") + "</span>" +
      "<span><i style='background:#ff9fd0'></i>" + bi("xG + xA (right axis)", "xG + xA (ציר ימני)") + "</span>" +
      "<span><i style='background:#d7ff3a'></i>" + bi("win", "ניצחון") + " <i style='background:#8a8f99'></i>" + bi("draw", "תיקו") + " <i style='background:#ff2a4d'></i>" + bi("loss", "הפסד") + "</span></div>" +
      "<p class='tp-note'>" + bi(n + " appearances, average rating " + (rated.length ? (rated.reduce(function (a, m) { return a + m[6]; }, 0) / rated.length).toFixed(2) : "–") + ". Click a match to open its Match Centre.",
        n + " הופעות, ציון ממוצע " + (rated.length ? (rated.reduce(function (a, m) { return a + m[6]; }, 0) / rated.length).toFixed(2) : "–") + ". לחיצה על משחק פותחת את מרכז המשחק.") + "</p>";
  }

  /* ---------- profile as a PNG: the pizza SVG with computed styles inlined, text redrawn on the canvas so the
     site's web fonts apply (an SVG drawn as an image can't use them) ---------- */
  function exportProfile() {
    var src = document.querySelector("#pcProfile .pc-pizza"); if (!src || !cur) return;
    var p = cur, S = 2, CW = 1080, CH = 1180, cv = document.createElement("canvas");
    cv.width = CW * S; cv.height = CH * S;
    var ctx = cv.getContext("2d"); ctx.scale(S, S);
    var clone = src.cloneNode(true), texts = [], catCol = {};
    // the active site design may re-colour the wedges: take legend and accent colours from what is on screen
    src.querySelectorAll(".pz-wedge").forEach(function (w) { catCol[M[w.getAttribute("data-k")].c] = getComputedStyle(w).fill; });
    var acc = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() || "#d7ff3a";
    var orig = src.querySelectorAll("*"), cl = clone.querySelectorAll("*");
    for (var i = 0; i < orig.length; i++) {
      var cs = getComputedStyle(orig[i]), el = cl[i];
      if (orig[i].tagName.toLowerCase() === "text") {
        texts.push({ x: +orig[i].getAttribute("x"), y: +orig[i].getAttribute("y"), t: orig[i].textContent, anchor: orig[i].getAttribute("text-anchor") || cs.textAnchor,
          font: cs.fontWeight + " " + cs.fontSize + " " + cs.fontFamily, fill: cs.fill, op: +cs.opacity, up: cs.textTransform === "uppercase" });
        el.parentNode.removeChild(el); continue;
      }
      ["fill", "stroke", "stroke-width", "stroke-dasharray", "opacity"].forEach(function (k) { el.setAttribute(k, cs.getPropertyValue(k)); });
      el.removeAttribute("class");
    }
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    clone.setAttribute("width", 560); clone.setAttribute("height", 440);
    var img = new Image(), url = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(new XMLSerializer().serializeToString(clone));
    img.onload = function () {
      var font = function (w, sz, fam) { return w + " " + sz + "px " + (fam === "d" ? "'Barlow Condensed', 'Arial Narrow', sans-serif" : "Barlow, Arial, sans-serif"); };
      ctx.fillStyle = "#0c0d10"; ctx.fillRect(0, 0, CW, CH);
      ctx.fillStyle = acc; ctx.fillRect(0, 0, CW, 8);
      ctx.textBaseline = "alphabetic"; ctx.textAlign = "left";
      ctx.fillStyle = "#f2f3f5"; ctx.font = font(800, 64, "d"); ctx.fillText(p.name.toUpperCase(), 56, 104);
      ctx.fillStyle = "#9aa0aa"; ctx.font = font(600, 24, "d");
      var gr = GROUPS.filter(function (x) { return x[0] === p.grp; })[0] || ["", p.grp];
      ctx.fillText((p.team + " · " + p.code + " · " + gr[1] + " · " + p.mins + " min · La Liga " + season.replace("-", "/")).toUpperCase(), 56, 144);
      var tmp = document.createElement("div"); tmp.innerHTML = kpis(p);
      var kx = 56;
      tmp.querySelectorAll("span").forEach(function (sp) {
        var b = sp.querySelector("b").textContent, l = sp.textContent.slice(b.length).toUpperCase();
        ctx.fillStyle = "#f2f3f5"; ctx.font = font(800, 44, "d"); ctx.fillText(b, kx, 214); var w = ctx.measureText(b).width;
        ctx.fillStyle = "#9aa0aa"; ctx.font = font(600, 18, "d"); ctx.fillText(l, kx + w + 8, 214); kx += w + 8 + ctx.measureText(l).width + 34;
      });
      var sc = 1.78, ox = (CW - 560 * sc) / 2, oy = 250;
      ctx.drawImage(img, ox, oy, 560 * sc, 440 * sc);
      texts.forEach(function (t) {
        ctx.save(); ctx.globalAlpha = isNaN(t.op) ? 1 : t.op; ctx.fillStyle = t.fill; ctx.textBaseline = "middle";
        ctx.textAlign = t.anchor === "middle" ? "center" : t.anchor === "end" ? "right" : "left";
        ctx.font = t.font.replace(/(\d+(?:\.\d+)?)px/, function (m0, n) { return (+n * sc) + "px"; });
        ctx.fillText(t.up ? t.t.toUpperCase() : t.t, ox + t.x * sc, oy + t.y * sc); ctx.restore();
      });
      var lx = 56, ly = CH - 92;
      ctx.font = font(600, 20, "d"); ctx.textBaseline = "middle";
      Object.keys(CAT).filter(function (c) { return metricsFor(p.grp).some(function (k) { return M[k].c === c; }); }).forEach(function (c) {
        ctx.fillStyle = catCol[c] || CCOL[c]; ctx.fillRect(lx, ly - 8, 16, 16); ctx.fillStyle = "#c9ccd2"; ctx.fillText(CAT[c][0].toUpperCase(), lx + 24, ly); lx += 24 + ctx.measureText(CAT[c][0].toUpperCase()).width + 30;
      });
      ctx.fillStyle = "#6c717b"; ctx.font = font(500, 18, "b"); ctx.textBaseline = "alphabetic";
      ctx.fillText("Percentile v " + gr[1].toLowerCase() + " with " + floor() + "+ minutes · 99 = best in the league at the position", 56, CH - 40);
      ctx.textAlign = "right"; ctx.fillStyle = acc; ctx.font = font(800, 22, "d"); ctx.fillText("XLALIGA", CW - 56, CH - 40);
      cv.toBlob(function (blob) {
        var a = document.createElement("a"); a.href = URL.createObjectURL(blob);
        a.download = (p.name + "_" + season).replace(/[^A-Za-z0-9_-]+/g, "_") + ".png"; document.body.appendChild(a); a.click();
        setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 500);
      }, "image/png");
    };
    img.src = url;
  }

  /* leaderboard for one stat: opened by clicking a wedge or its label */
  function renderBoard(scroll) {
    var host = document.getElementById("pcBoard"), p = cur, k = boardK;
    if (!host || !p || !k || !M[k]) return;
    var gk = M[k].c === "keep" || p.grp === "GK";
    var scope = gk ? "pos" : boardScope, F = scope === "all" ? "pctAll" : "pct";
    var list = POOL.filter(function (q) { return v(q, k) != null && (scope === "all" ? q.grp !== "GK" : q.grp === p.grp); })
      .sort(function (a, b) { return (v(b, k) - v(a, k)) * M[k].dir || b.mins - a.mins; });
    var at = list.indexOf(p), top = list.slice(0, 10), max = Math.max.apply(null, list.map(function (q) { return Math.abs(v(q, k)); })) || 1;
    function row(q, i) {
      var val = v(q, k), w = M[k].dir > 0 ? Math.abs(val) / max * 100 : (q[F][k] || 0);
      return "<button class='pc-brow" + (q === p ? " me" : "") + "' data-k='" + esc(key(q)) + "'><span class='pc-rank'>" + (i + 1) + "</span>" +
        (crestUrl(q.team) ? "<img src='" + esc(crestUrl(q.team)) + "' width='18' height='18' alt=''>" : "<i></i>") +
        "<span class='pc-bname'><b>" + esc(q.name) + "</b><em>" + esc(q.team) + " · " + esc(q.code) + " · " + q.mins + "′</em></span>" +
        "<span class='pc-bbar'><i style='width:" + Math.max(2, w).toFixed(1) + "%;background:" + CCOL[M[k].c] + "'></i></span>" +
        "<b class='pc-bval'>" + fmt(k, val) + "</b><span class='pc-bpct'>" + (q[F][k] != null ? q[F][k] : "–") + "</span></button>";
    }
    var rows = top.map(row).join("");
    if (at >= 10) rows += "<div class='pc-bgap'>…</div>" + row(p, at);
    var grp = GROUPS.filter(function (g) { return g[0] === p.grp; })[0] || ["", p.grp, p.grp];
    var scopes = gk ? "" : "<div class='seg' role='group'>" + [["pos", grp[1], grp[2]], ["all", "All outfield players", "כל שחקני השדה"]].map(function (o) {
      return "<button class='seg-btn" + (scope === o[0] ? " active" : "") + "' data-b='" + o[0] + "'>" + bi(o[1], o[2]) + "</button>"; }).join("") + "</div>";
    host.innerHTML = "<div class='pc-bhead'><div class='tp-h4'>" + bi("Top players · ", "המובילים · ") + bi(M[k].en, M[k].he) + (M[k].p90 ? bi(" per 90", " ל־90") : "") +
      (M[k].dir < 0 ? bi(" (fewer is better)", " (פחות זה טוב)") : "") + "</div>" + scopes +
      "<button class='seg-btn pc-bclose' aria-label='Close'>×</button></div>" +
      "<div class='pc-bcols'><span></span><span></span><span></span><span></span><span>" + bi(M[k].p90 ? "/ 90" : "value", M[k].p90 ? "ל־90" : "ערך") + "</span><span>" + bi("pct", "אחוזון") + "</span></div>" +
      rows + "<p class='tp-note'>" + bi(p.name + " is " + ordinal(at + 1) + " of " + list.length + ". Players with " + floor() + "+ minutes; click a name to open that profile.",
        p.name + " במקום " + (at + 1) + " מתוך " + list.length + ". שחקנים עם " + floor() + "+ דקות; לחיצה על שם פותחת את הפרופיל.") + "</p>";
    host.querySelectorAll(".pc-brow").forEach(function (b) { b.addEventListener("click", function () { var q = find(b.getAttribute("data-k")); if (q) { select(q); document.getElementById("pcProfile").scrollIntoView({ behavior: "smooth", block: "start" }); } }); });
    host.querySelectorAll("[data-b]").forEach(function (b) { b.addEventListener("click", function () { boardScope = b.getAttribute("data-b"); renderBoard(false); }); });
    host.querySelector(".pc-bclose").addEventListener("click", function () { boardK = null; renderProfile(); });
    if (scroll) host.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }
  function ordinal(n) { var s2 = ["th", "st", "nd", "rd"], m = n % 100; return n + (s2[(m - 20) % 10] || s2[m] || s2[0]); }
  function grpName(g) { var o = GROUPS.filter(function (x) { return x[0] === g; })[0]; return o ? bi(o[1], o[2]) : g; }

  /* ---------- 3 · player v player ---------- */
  function renderVs() {
    var host = document.getElementById("pcVs");
    if (!vsA || !vsB) { host.innerHTML = "<div class='empty'>" + bi("Pick two players", "בחר שני שחקנים") + "</div>"; return; }
    var ks = MET.map(function (m) { return m[0]; }).filter(function (k) { return M[k].c !== "keep" || (vsA.grp === "GK" && vsB.grp === "GK"); });
    var cross = vsA.grp !== vsB.grp, sc = vsScale === "auto" ? (cross ? "all" : "pos") : vsScale, F = sc === "all" ? "pctAll" : "pct";
    var scaleBar = "<div class='cmp-controls pc-vs-scale'><div class='seg' role='group'>" +
      [["pos", "v own position", "מול העמדה של כל אחד"], ["all", "v all outfield players", "מול כל שחקני השדה"]].map(function (o) {
        return "<button class='seg-btn" + (sc === o[0] ? " active" : "") + "' data-v='" + o[0] + "'>" + bi(o[1], o[2]) + "</button>"; }).join("") + "</div>" +
      "<span class='pc-count'>" + (cross
        ? bi("Different positions (" + vsA.code + " v " + vsB.code + "): bars use one yardstick, every outfield player, so they are comparable.",
             "עמדות שונות (" + vsA.code + " מול " + vsB.code + "): הפסים לפי קנה מידה אחד, כל שחקני השדה, כך שאפשר להשוות ביניהם.")
        : bi("Same position group.", "אותה קבוצת עמדות.")) + "</span></div>";
    var winsA = 0, winsB = 0, lastC = null, rows = "";
    ks.forEach(function (k) {
      if (M[k].c !== lastC) { lastC = M[k].c; rows += "<div class='vs-g'>" + bi(CAT[lastC][0], CAT[lastC][1]) + "</div>"; }
      var a = v(vsA, k), b = v(vsB, k), pa = vsA[F][k] || 0, pb = vsB[F][k] || 0;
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
    host.innerHTML = scaleBar + "<div class='vs-head'>" + side(vsA, winsA, "") + "<div class='vs-mid'>" + bi("VS", "מול") + "</div>" + side(vsB, winsB, " b") + "</div><div class='vs-rows'>" + rows + "</div>";
    host.querySelectorAll(".pc-vs-scale .seg-btn").forEach(function (b) { b.addEventListener("click", function () { vsScale = b.getAttribute("data-v"); renderVs(); }); });
  }

  /* ---------- 4 · best by position ---------- */
  function renderBest() {
    document.getElementById("pcBest").innerHTML = ["GK", "CB", "FB", "CM", "AM", "FW"].map(function (g) {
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
    renderProfile(); renderScatter(); renderCareer(); renderFinish();
  }
  function fillSelect(sel, val) {
    sel.innerHTML = Object.keys(CAT).map(function (c) {
      return "<optgroup label='" + esc(he() ? CAT[c][1] : CAT[c][0]) + "'>" + MET.filter(function (m) { return m[1] === c; })
        .map(function (m) { return "<option value='" + m[0] + "'" + (m[0] === val ? " selected" : "") + ">" + esc(he() ? m[3] : m[2]) + "</option>"; }).join("") + "</optgroup>";
    }).join("");
  }
  /* ---------- 5 · season by season + 6 · finishing v xG ----------
     Other seasons' bundles load on demand (when these sections come into view), then the same player is found in
     each season by WhoScored player id (falling back to the name) and ranked against that season's position group. */
  var SEASONS = Object.keys(IDX.seasons).sort(), allLoading = false;
  // one slim file (data/players_all.js, ~0.4 MB) carries every season's player stats for sections 5-6
  function seasonsReady() { return !!window.LL_PSEASONS || SEASONS.every(function (s) { return (window.LL_PLAYERS || {})[s] && window.LL_TEAMPAGE[s]; }); }
  function loadAllSeasons() {
    if (allLoading || seasonsReady()) return;
    allLoading = true;
    load("data/players_all.js", function () { allLoading = false; renderCareer(); renderFinish(); });
  }
  function sLab(s) { return s.slice(2, 4) + "/" + s.slice(5, 7); }
  function sameIn(p, s) {
    var r = poolFor(s), c = r.all.filter(function (q) { return p.pid ? String(q.pid) === String(p.pid) : q.name === p.name; });
    if (!c.length && p.pid) c = r.all.filter(function (q) { return q.name === p.name; });
    if (!c.length) return null;
    // a mid-season move gives two rows: sum them, keep the club with more minutes
    c.sort(function (a, b) { return b.mins - a.mins; });
    if (c.length === 1) return c[0];
    var t = Object.assign({}, c[0]);
    MET.concat([["npg"], ["xg"], ["mp"], ["gk_goals_prevented"], ["gk_goals_conceded"]]).forEach(function (m) {
      var k = m[0]; if (k === "pass_pct" || k === "xt_added_p90" || DER[k]) return;
      t[k] = c.reduce(function (a, q) { return a + (q[k] || 0); }, 0);
    });
    t.mins = c.reduce(function (a, q) { return a + q.mins; }, 0); t.pct = null; t.moved = c.map(function (q) { return q.team; });
    return t;
  }
  function seasonRow(p, s) {
    var q = sameIn(p, s); if (!q) return { s: s };
    var r = poolFor(s), grp = q.grp !== "?" ? q.grp : p.grp, peers = r.by[grp] || [], pct = {};
    metricsFor(p.grp).forEach(function (k) {
      if (q.pct && q.grp === grp && q.pct[k] != null) { pct[k] = q.pct[k]; return; }
      var x = v(q, k); if (x == null || !peers.length) return;
      pct[k] = pctIn(x, k, peers.map(function (y) { return v(y, k); }).filter(function (y) { return y != null; }).sort(function (a, b) { return a - b; }));
    });
    var role = ROLE[p.grp] || [], rs = role.filter(function (k) { return pct[k] != null; });
    return { s: s, q: q, grp: grp, pct: pct, low: q.mins < r.f, f: r.f,
      score: rs.length ? Math.round(rs.reduce(function (a, k) { return a + pct[k]; }, 0) / rs.length) : null };
  }
  function heat(pc) {
    if (pc == null) return "";
    var a = Math.abs(pc - 50) / 50;
    return pc >= 50 ? "background:rgba(215,255,58," + (a * 0.85).toFixed(2) + ");" + (a > 0.55 ? "color:#0c0d10;" : "")
      : "background:rgba(255,42,77," + (a * 0.7).toFixed(2) + ");";
  }
  function renderCareer() {
    var host = document.getElementById("pcCareer"); if (!host) return;
    if (!cur) { host.innerHTML = ""; return; }
    if (!seasonsReady()) {
      host.innerHTML = "<div class='empty'>" + bi("Loading every season…", "טוען את כל העונות…") + "</div>";
      renderRisers(); return;
    }
    var p = cur, rows = SEASONS.map(function (s) { return seasonRow(p, s); }), have = rows.filter(function (r) { return r.q; });
    var ks = metricsFor(p.grp);
    var th = "<tr><th></th>" + rows.map(function (r) { return "<th class='" + (r.s === season ? "now" : "") + "'>" + sLab(r.s) + "</th>"; }).join("") + "</tr>";
    function line(label, fn, cls) { return "<tr class='" + (cls || "") + "'><td class='pc-ck'>" + label + "</td>" + rows.map(function (r) { return "<td" + (r.s === season ? " class='now'" : "") + ">" + (r.q ? fn(r) : "<span class='pc-na'>–</span>") + "</td>"; }).join("") + "</tr>"; }
    var body = line(bi("Club", "קבוצה"), function (r) { return (crestUrl(r.q.team) ? "<img src='" + esc(crestUrl(r.q.team)) + "' width='18' height='18' alt='' title='" + esc((r.q.moved || [r.q.team]).join(" + ")) + "'>" : esc(r.q.team)); }) +
      line(bi("Position", "עמדה"), function (r) { return esc(r.q.code) + (r.grp !== p.grp ? "<sup title='other group'>*</sup>" : ""); }) +
      line(bi("Minutes", "דקות"), function (r) { return "<span class='" + (r.low ? "pc-low" : "") + "'>" + r.q.mins + "</span>"; }) +
      line(bi("Goals · assists", "שערים · בישולים"), function (r) { return (r.q.g || 0) + " · " + (r.q.a || 0); }) +
      line("<b>" + bi("Role score", "ציון תפקיד") + "</b>", function (r) { return r.score == null ? "–" : "<b class='pc-cell' style='" + heat(r.score) + "'>" + r.score + "</b>"; }, "pc-crole");
    var lastC = null;
    ks.forEach(function (k) {
      if (M[k].c !== lastC) { lastC = M[k].c; body += "<tr class='pc-cgrp'><td colspan='" + (rows.length + 1) + "' style='color:" + CCOL[lastC] + "'>" + bi(CAT[lastC][0], CAT[lastC][1]) + "</td></tr>"; }
      body += line(bi(PZ_LAB[k] ? PZ_LAB[k][0] : M[k].en, PZ_LAB[k] ? PZ_LAB[k][1] : M[k].he), function (r) {
        var pc = r.pct[k], x = v(r.q, k);
        return "<span class='pc-cell" + (r.low ? " low" : "") + "' style='" + heat(pc) + "' data-tip='" + esc(sLab(r.s) + " · " + M[k].en + ": " + fmt(k, x) + (M[k].p90 ? " / 90" : "") + " · percentile " + (pc == null ? "–" : pc)) + "'>" + (pc == null ? "–" : pc) + "</span>";
      });
    });
    var first = have[0], last = have[have.length - 1];
    var story = have.length < 2 ? bi(p.name + " has only one scraped La Liga season.", "יש ל־" + p.name + " רק עונה אחת בנתונים.")
      : bi("Role score " + (first.score == null ? "–" : first.score) + " in " + sLab(first.s) + " → " + (last.score == null ? "–" : last.score) + " in " + sLab(last.s) + ".",
           "ציון תפקיד " + (first.score == null ? "–" : first.score) + " ב־" + sLab(first.s) + " ← " + (last.score == null ? "–" : last.score) + " ב־" + sLab(last.s) + ".");
    host.innerHTML = "<div class='pc-chead'><b class='pc-pname'>" + esc(p.name) + "</b><span class='pc-sub'>" + story + "</span></div>" +
      "<div class='pc-ctable'><table class='pc-career'>" + th + body + "</table></div>" +
      "<p class='tp-note'>" + bi("Each cell is that season's percentile against the same position group (role score = average over the " + grpName(p.grp).replace(/<[^>]+>/g, "") + " key stats). Faded = under that season's minutes floor; * = played another position that season.",
        "כל תא הוא האחוזון באותה עונה מול אותה קבוצת עמדות (ציון תפקיד = ממוצע המדדים החשובים לעמדה). חיוור = מתחת לרף הדקות של אותה עונה; * = שיחק בעמדה אחרת באותה עונה.") + "</p>";
    renderRisers();
  }
  // biggest movers since last season, by role score
  function renderRisers() {
    var host = document.getElementById("pcRisers"); if (!host) return;
    var i = SEASONS.indexOf(season), prev = SEASONS[i - 1];
    if (!prev) { host.innerHTML = "<p class='tp-note'>" + bi("No earlier season to compare with.", "אין עונה קודמת להשוואה.") + "</p>"; return; }
    if (!seasonsReady()) { host.innerHTML = ""; return; }
    var moves = POOL.filter(inGroup).filter(function (p) { return p.grp !== "GK"; }).map(function (p) {
      var a = seasonRow(p, prev), b = seasonRow(p, season);
      return a.q && !a.low && b.score != null && a.score != null ? { p: p, from: a.score, to: b.score, d: b.score - a.score } : null;
    }).filter(Boolean);
    function col(list, up) {
      return "<div class='pc-best-col'><div class='pc-best-h' style='border-color:" + (up ? "#d7ff3a" : "#ff2a4d") + "'>" + (up ? bi("Biggest risers", "העליות הגדולות") : bi("Biggest drops", "הירידות הגדולות")) +
        "<em>" + bi("role score " + sLab(prev) + " → " + sLab(season), "ציון תפקיד " + sLab(prev) + " ← " + sLab(season)) + "</em></div>" +
        list.map(function (o) {
          return "<button class='pc-sim' data-k='" + esc(key(o.p)) + "'>" + (crestUrl(o.p.team) ? "<img src='" + esc(crestUrl(o.p.team)) + "' width='18' height='18' alt=''>" : "<i></i>") +
            "<span><b>" + esc(o.p.name) + "</b><em>" + esc(o.p.team) + " · " + esc(o.p.code) + " · " + o.from + " → " + o.to + "</em></span><i style='color:" + (up ? "#d7ff3a" : "#ff2a4d") + "'>" + (o.d > 0 ? "+" : "") + o.d + "</i></button>";
        }).join("") + "</div>";
    }
    var up = moves.slice().sort(function (a, b) { return b.d - a.d; }).slice(0, 6), dn = moves.slice().sort(function (a, b) { return a.d - b.d; }).slice(0, 6);
    host.innerHTML = moves.length ? col(up, true) + col(dn, false) : "<p class='tp-note'>" + bi("No player qualifies in both seasons.", "אין שחקן שעומד ברף בשתי העונות.") + "</p>";
    host.querySelectorAll(".pc-sim").forEach(function (b) { b.addEventListener("click", function () { select(find(b.getAttribute("data-k"))); document.getElementById("pcCareerH").scrollIntoView({ behavior: "smooth", block: "start" }); }); });
  }

  function renderFinish() {
    var host = document.getElementById("pcFinish"); if (!host) return;
    var list = POOL.filter(inGroup).filter(function (p) { return p.grp !== "GK" && (p.npxg || 0) >= 1; });
    if (!list.length) { host.innerHTML = "<div class='empty'>" + bi("No players match the filter", "אין שחקנים שמתאימים לסינון") + "</div>"; return; }
    var W = 980, H = 560, pl = 56, pr = 24, pt = 20, pb = 48;
    var mx = Math.max.apply(null, list.map(function (p) { return Math.max(p.npxg, p.npg || 0); })) * 1.06 + 0.5;
    function X(x) { return pl + x / mx * (W - pl - pr); }
    function Y(y) { return H - pb - y / mx * (H - pt - pb); }
    // 90% band of goals a finisher of average skill scores from that xG (Poisson, normal approx.)
    var lo = [], hi = [];
    for (var x = 0; x <= mx + 0.001; x += mx / 60) { var sd = 1.645 * Math.sqrt(x); hi.push(X(x).toFixed(1) + "," + Y(Math.min(mx, x + sd)).toFixed(1)); lo.unshift(X(x).toFixed(1) + "," + Y(Math.max(0, x - sd)).toFixed(1)); }
    var g = "<rect x='" + pl + "' y='" + pt + "' width='" + (W - pl - pr) + "' height='" + (H - pt - pb) + "' class='cmp-frame'/>" +
      "<polygon points='" + hi.concat(lo).join(" ") + "' class='pc-band'/>" +
      "<line x1='" + X(0) + "' y1='" + Y(0) + "' x2='" + X(mx) + "' y2='" + Y(mx) + "' class='cmp-avg'/>";
    for (var t = 0; t <= mx; t += mx > 20 ? 5 : 2) g += "<text x='" + X(t).toFixed(1) + "' y='" + (H - pb + 16) + "' class='cmp-lab mid'>" + t + "</text><text x='" + (pl - 6) + "' y='" + (Y(t) + 4).toFixed(1) + "' class='cmp-lab end'>" + t + "</text>";
    var diff = function (p) { return (p.npg || 0) - p.npxg; };
    var named = {}; list.slice().sort(function (a, b) { return Math.abs(diff(b)) - Math.abs(diff(a)); }).slice(0, 8).forEach(function (p) { named[key(p)] = 1; });
    list.slice().sort(function (a, b) { return b.npxg - a.npxg; }).slice(0, 4).forEach(function (p) { named[key(p)] = 1; });
    if (cur) named[key(cur)] = 1;
    var place = placer(W, pl, pr);
    list.sort(function (a, b) { return (named[key(a)] ? 1 : 0) - (named[key(b)] ? 1 : 0); }).forEach(function (p) {
      var cx = X(p.npxg), cy = Y(p.npg || 0), on = cur && key(cur) === key(p), d = diff(p), nm = named[key(p)] && place(cx, cy, p.name.toUpperCase());
      var tip = p.name + " (" + p.team + ") · " + (p.npg || 0) + " non-penalty goals from " + p.npxg.toFixed(1) + " npxG (" + (d >= 0 ? "+" : "") + d.toFixed(1) + ") · " + (p.shots || 0) + " shots";
      g += "<g class='pc-dot" + (on ? " on" : "") + "' data-k='" + esc(key(p)) + "' data-tip='" + esc(tip) + "'><circle cx='" + cx.toFixed(1) + "' cy='" + cy.toFixed(1) + "' r='" + (on ? 7 : nm ? 5.5 : 4) + "' fill='" + GCOL[p.grp] + "'/>" +
        (nm ? "<text x='" + nm.x.toFixed(1) + "' y='" + nm.y.toFixed(1) + "' text-anchor='" + nm.a + "' class='pc-name'>" + esc(p.name) + "</text>" : "") + "</g>";
    });
    g += "<text x='" + (W - pr) + "' y='" + (H - 12) + "' class='cmp-axlab end'>" + (he() ? "xG בלי פנדלים →" : "Non-penalty xG →") + "</text>" +
      "<text transform='translate(16," + pt + ") rotate(-90)' class='cmp-axlab end'>" + (he() ? "שערים בלי פנדלים →" : "Non-penalty goals →") + "</text>" +
      "<text x='" + (X(mx * 0.62)) + "' y='" + (Y(mx * 0.62) - 10) + "' class='cmp-lab' transform='rotate(" + (-Math.atan2(Y(0) - Y(mx), X(mx) - X(0)) * 180 / Math.PI).toFixed(1) + " " + X(mx * 0.62) + " " + (Y(mx * 0.62) - 10) + ")'>" + (he() ? "שערים = xG" : "goals = xG") + "</text>";
    var over = list.slice().sort(function (a, b) { return diff(b) - diff(a); }), under = over.slice().reverse();
    function mini(arr, up) {
      return "<div class='pc-best-col'><div class='pc-best-h' style='border-color:" + (up ? "#d7ff3a" : "#ff2a4d") + "'>" + (up ? bi("Beating their xG", "מעל ה־xG") : bi("Below their xG", "מתחת ל־xG")) + "</div>" +
        arr.slice(0, 5).map(function (p) {
          var d = diff(p);
          return "<button class='pc-sim' data-k='" + esc(key(p)) + "'>" + (crestUrl(p.team) ? "<img src='" + esc(crestUrl(p.team)) + "' width='18' height='18' alt=''>" : "<i></i>") +
            "<span><b>" + esc(p.name) + "</b><em>" + (p.npg || 0) + (he() ? " שערים מ־" : " goals from ") + p.npxg.toFixed(1) + " npxG</em></span><i style='color:" + (up ? "#d7ff3a" : "#ff2a4d") + "'>" + (d >= 0 ? "+" : "") + d.toFixed(1) + "</i></button>";
        }).join("") + "</div>";
    }
    host.innerHTML = "<svg viewBox='0 0 " + W + " " + H + "' class='cmp-svg'>" + g + "</svg>" +
      "<div class='tp-legend'><span><i class='pc-band-key'></i>" + bi("90% of what an average finisher scores from that xG", "90% ממה שמסיים ממוצע מבקיע מה־xG הזה") + "</span></div>" +
      "<div class='pc-finish-side'><div id='pcFinishMe'></div><div class='pc-finish-lists'>" + mini(over, true) + mini(under, false) + "</div></div>";
    host.querySelectorAll("[data-k]").forEach(function (el) { el.addEventListener("click", function () { select(find(el.getAttribute("data-k"))); }); });
    renderFinishMe();
  }
  // the selected player's finishing in every season, with the running total
  function renderFinishMe() {
    var host = document.getElementById("pcFinishMe"); if (!host || !cur) return;
    var p = cur;
    if (!seasonsReady()) { host.innerHTML = "<div class='empty'>" + bi("Loading every season…", "טוען את כל העונות…") + "</div>"; return; }
    var rows = SEASONS.map(function (s) { var q = sameIn(p, s); return q ? { s: s, g: q.npg || 0, x: q.npxg || 0, sh: q.shots || 0 } : null; }).filter(Boolean);
    var G = 0, X2 = 0, mxv = Math.max.apply(null, rows.map(function (r) { return Math.max(r.g, r.x); }).concat([1]));
    var bars = rows.map(function (r) {
      G += r.g; X2 += r.x; var d = r.g - r.x, sd = 1.645 * Math.sqrt(r.x), out = Math.abs(d) > sd;
      return "<div class='pc-frow" + (r.s === season ? " now" : "") + "'><span class='pc-fs'>" + sLab(r.s) + "</span>" +
        "<span class='pc-fbars'><i class='x' style='width:" + (r.x / mxv * 100).toFixed(1) + "%'></i><i class='g' style='width:" + (r.g / mxv * 100).toFixed(1) + "%'></i></span>" +
        "<span class='pc-fn'>" + r.g + " / " + r.x.toFixed(1) + "</span><b class='pc-fd' style='color:" + (d >= 0 ? "#d7ff3a" : "#ff5c7a") + "'>" + (d >= 0 ? "+" : "") + d.toFixed(1) + (out ? " !" : "") + "</b></div>";
    }).join("");
    var D2 = G - X2, now = rows.filter(function (r) { return r.s === season; })[0], past = rows.filter(function (r) { return r.s !== season; });
    var pg = past.reduce(function (a, r) { return a + r.g; }, 0), px = past.reduce(function (a, r) { return a + r.x; }, 0);
    var note = bi(rows.length + (rows.length === 1 ? " season: " : " seasons: ") + G + " non-penalty goals from " + X2.toFixed(1) + " npxG (" + (D2 >= 0 ? "+" : "") + D2.toFixed(1) + ")." +
      (now && past.length && px > 0 ? " Before this season they scored " + (pg / px).toFixed(2) + " goals per xG; this season " + (now.x > 0 ? (now.g / now.x).toFixed(2) : "–") + "." : ""),
      rows.length + " עונות: " + G + " שערים בלי פנדלים מ־" + X2.toFixed(1) + " xG (" + (D2 >= 0 ? "+" : "") + D2.toFixed(1) + ")." +
      (now && past.length && px > 0 ? " לפני העונה: " + (pg / px).toFixed(2) + " שערים לכל xG; העונה " + (now.x > 0 ? (now.g / now.x).toFixed(2) : "–") + "." : ""));
    host.innerHTML = "<div class='tp-h4'>" + esc(p.name) + bi(" · finishing by season", " · סיום לפי עונה") + "</div>" +
      "<div class='pc-fkey'><span><i class='x'></i>npxG</span><span><i class='g'></i>" + bi("non-penalty goals", "שערים בלי פנדלים") + "</span><span>! = " + bi("outside the 90% band", "מחוץ לטווח ה־90%") + "</span></div>" +
      bars + "<p class='tp-note'>" + note + "</p>";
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
    renderScatter(); renderProfile(); renderVs(); renderBest(); renderCareer(); renderFinish();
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
    var lazy = function () { loadAllSeasons(); };
    if ("IntersectionObserver" in window) {
      var io = new IntersectionObserver(function (es) { if (es.some(function (e) { return e.isIntersecting; })) { io.disconnect(); lazy(); } }, { rootMargin: "600px 0px" });
      ["pcCareerH", "pcFinishH"].forEach(function (id) { var el = document.getElementById(id); if (el) io.observe(el); });
    } else setTimeout(lazy, 1500);
  }
  start();
})();
