/* Club comparison page (compare.html). Reads data/<season>.js (standings, matches, crests) and
   team_pages/<season>.js (build_team_pages.py: every metric as [value, rank] per club, league averages).
   Four graphics: rank grid, one-metric strip, style map (scatter), position race (bump chart).
   URL: compare.html#<season>. Hebrew via data-he on every generated label. */
(function () {
  "use strict";
  var IDX = window.LL_INDEX;
  window.LL_DATA = window.LL_DATA || { seasons: {} };
  window.LL_TEAMPAGE = window.LL_TEAMPAGE || {};
  var ACC = "#d7ff3a", RED = "#ff2a4d", BLUE = "#9fd0ff";
  var season, D, TP, stripKey = "xg", mapX = "xg", mapY = "xga", sortKey = null, sortDir = 1;
  var tooltip = document.getElementById("tooltip");

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function bi(en, he, tag, cls) { tag = tag || "span"; return "<" + tag + (cls ? ' class="' + cls + '"' : "") + ' data-he="' + esc(he) + '">' + esc(en) + "</" + tag + ">"; }
  function he() { return document.documentElement.getAttribute("data-site-lang") === "he"; }   // set by brand.js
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
  function plain(t) { return String(t).normalize("NFD").replace(/[̀-ͯ]/g, ""); }
  function teamColour(t) {
    var c = (IDX.teamColors || {})[t] || (IDX.teamColors || {})[plain(t)] || ["#b9bfc9"];
    var hex = c[0].replace("#", ""), r = parseInt(hex.substr(0, 2), 16), g = parseInt(hex.substr(2, 2), 16), b = parseInt(hex.substr(4, 2), 16);
    // dark kit colours vanish on the carbon ground: lift them toward white
    var lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
    if (lum < 0.45) { var k = (0.45 - lum) / 0.45 * 0.65 + 0.2; r += (255 - r) * k; g += (255 - g) * k; b += (255 - b) * k; }
    return "rgb(" + Math.round(r) + "," + Math.round(g) + "," + Math.round(b) + ")";
  }
  function crestUrl(t) { return (D.crests || {})[t] || ""; }
  function teamUrl(t) { return "team.html#" + encodeURIComponent(season) + "/" + encodeURIComponent(t); }

  /* ---------- metric catalogue: dir hi = higher is better, lo = lower is better, n = style (neither) ---------- */
  var G = { att: ["Attack", "התקפה"], def: ["Defence", "הגנה"], press: ["Pressing & duels", "לחץ ודו־קרבות"], style: ["Style", "סגנון"] };
  var C = [
    ["xg", "att", "hi", "Chance creation", "יצירת מצבים", "xG / game", "xG למשחק", 2],
    ["gf", "att", "hi", "Goals scored", "שערי זכות", "goals / game", "שערים למשחק", 2],
    ["shots", "att", "hi", "Shots", "בעיטות", "shots / game", "בעיטות למשחק", 1],
    ["finish", "att", "hi", "Finishing vs xG", "גימור מול xG", "goals − xG / game", "שערים פחות xG למשחק", 2],
    ["box", "att", "hi", "Box entries", "כניסות לרחבה", "per game", "למשחק", 1],
    ["cross", "att", "hi", "Crossing", "הגבהות", "completed / game", "מוצלחות למשחק", 1],
    ["setGF", "att", "hi", "Set-piece threat", "איום ממצבים נייחים", "goals / game", "שערים למשחק", 2],
    ["fastGF", "att", "hi", "Counter-attacks", "מתפרצות", "goals / game", "שערים למשחק", 2],
    ["headGF", "att", "hi", "Aerial threat", "איום באוויר", "headed goals / game", "שערי ראש למשחק", 2],
    ["xga", "def", "lo", "Chances allowed", "מצבים ליריבה", "xG against / game", "xG נגד למשחק", 2],
    ["ga", "def", "lo", "Goals conceded", "שערי חובה", "goals / game", "שערים למשחק", 2],
    ["shotsA", "def", "lo", "Shots allowed", "בעיטות ליריבה", "shots / game", "בעיטות למשחק", 1],
    ["bigA", "def", "lo", "Big chances allowed", "הזדמנויות גדולות ליריבה", "per game", "למשחק", 2],
    ["keep", "def", "hi", "Defending vs xG", "הגנה מול xG", "xG − goals against / game", "xG פחות שערים נגד למשחק", 2],
    ["boxA", "def", "lo", "Box entries allowed", "כניסות לרחבה ליריבה", "per game", "למשחק", 1],
    ["crossA", "def", "lo", "Crosses allowed", "הגבהות ליריבה", "completed / game", "מוצלחות למשחק", 1],
    ["setGA", "def", "lo", "Set-piece defending", "הגנה במצבים נייחים", "goals against / game", "שערים נגד למשחק", 2],
    ["headGA", "def", "lo", "Aerial defending", "הגנה באוויר", "headed goals against / game", "שערי ראש נגד למשחק", 2],
    ["lateGA", "def", "lo", "Late-game defending", "הגנה בסיום המשחק", "goals against after 75′ / game", "שערים נגד אחרי 75′ למשחק", 2],
    ["ppda", "press", "lo", "Pressing (PPDA)", "לחץ (PPDA)", "opp. passes per defensive action", "מסירות יריבה לפעולה הגנתית", 1],
    ["highTO", "press", "hi", "High ball wins", "חטיפות גבוהות", "won within ~40 m of goal / game", "בטווח ~40 מ׳ מהשער, למשחק", 1],
    ["cpress", "press", "hi", "Counter-press", "לחץ אחרי איבוד", "% of losses won back in 5 s", "% מהאיבודים שהוחזרו תוך 5 שנ׳", 1],
    ["tilt", "press", "hi", "Field tilt", "שליטה בשטח", "% of final-third passes", "% מהמסירות בשליש האחרון", 1],
    ["aerial", "press", "hi", "Aerial duels won", "דו־קרבות אוויר", "% won", "% ניצחון", 1],
    ["fouls", "press", "lo", "Fouls", "עבירות", "committed / game", "למשחק", 1],
    ["pressShot", "press", "hi", "Press to shot", "מלחץ לבעיטה", "high ball wins → shot within 10 s / game", "חטיפות גבוהות שהובילו לבעיטה תוך 10 שנ׳, למשחק", 2],
    ["ownLoss", "press", "lo", "Losses in own third", "איבודים בשליש שלה", "open-play losses / game", "איבודים במשחק פתוח, למשחק", 1],
    ["poss", "style", "n", "Possession", "החזקת כדור", "% of the ball", "% מהכדור", 1],
    ["block", "style", "n", "Block height", "גובה הבלוק", "avg x of ball wins (0 = own goal)", "גובה ממוצע של חטיפות (0 = השער שלה)", 1],
    ["long", "style", "n", "Long balls", "כדורים ארוכים", "% of open-play passes", "% מהמסירות במשחק פתוח", 1],
    ["gkShort", "style", "n", "Short goal kicks", "בעיטות שער קצרות", "% that stay in own third", "% שנשארות בשליש שלה", 0]
  ];
  var BY = {}; C.forEach(function (c) { BY[c[0]] = { k: c[0], g: c[1], dir: c[2], en: c[3], he: c[4], uen: c[5], uhe: c[6], dp: c[7] }; });
  function fmt(k, v) { return v == null ? "–" : (Math.round(v * Math.pow(10, BY[k].dp)) / Math.pow(10, BY[k].dp)).toFixed(BY[k].dp); }
  function avail() { return C.map(function (c) { return c[0]; }).filter(function (k) { return TP.league[k] != null; }); }
  function teams() { return Object.keys(TP.teams); }
  function val(t, k) { var m = (TP.teams[t].metrics || {})[k]; return m ? m[0] : null; }
  function rank(t, k) { var m = (TP.teams[t].metrics || {})[k]; return m ? m[1] : null; }
  function tableRank(t) { var r = (D.standings || []).filter(function (s) { return s.team === t; })[0]; return r ? r.rank : 99; }
  function label(k) { return he() ? BY[k].he : BY[k].en; }

  /* ---------- 1 · rank grid ---------- */
  function cellBg(k, r, n) {
    var t = (r - 1) / Math.max(1, n - 1);
    if (BY[k].dir === "n") return "rgba(159,208,255," + (0.08 + (1 - t) * 0.62).toFixed(2) + ")";
    if (t < 0.5) return "rgba(215,255,58," + ((0.5 - t) * 2 * 0.8).toFixed(2) + ")";
    return "rgba(255,42,77," + ((t - 0.5) * 2 * 0.75).toFixed(2) + ")";
  }
  function renderGrid() {
    var keys = avail(), n = TP.n, list = teams();
    list.sort(function (a, b) {
      if (!sortKey) return tableRank(a) - tableRank(b);
      return ((rank(a, sortKey) || 99) - (rank(b, sortKey) || 99)) * sortDir;
    });
    var head = "<thead><tr><th class='cmp-pos'>#</th><th class='team'>" + bi("Club", "קבוצה") + "</th>";
    var groupRow = "<tr class='cmp-groups'><th></th><th></th>";
    var lastG = null, span = 0, cells = [];
    keys.forEach(function (k, i) {
      if (BY[k].g !== lastG) { if (lastG) cells.push([lastG, span]); lastG = BY[k].g; span = 0; }
      span++;
      head += "<th class='cmp-k" + (sortKey === k ? " on" : "") + (i && BY[keys[i - 1]].g !== BY[k].g ? " gstart" : "") + "' data-k='" + k + "' title='" +
        esc(BY[k].en + " · " + BY[k].uen) + "'><span class='cmp-vert'>" + bi(BY[k].en, BY[k].he) + "</span></th>";
    });
    cells.push([lastG, span]);
    cells.forEach(function (c, i) { groupRow += "<th colspan='" + c[1] + "' class='cmp-g cmp-g-" + c[0] + (i ? " gstart" : "") + "'>" + bi(G[c[0]][0], G[c[0]][1]) + "</th>"; });
    head = "<thead>" + groupRow + "</tr>" + head.slice(7) + "</tr></thead>";
    var body = "<tbody>" + list.map(function (t) {
      return "<tr><td class='cmp-pos'>" + tableRank(t) + "</td><td class='team'><a class='team-link' href='" + teamUrl(t) + "'>" +
        (crestUrl(t) ? "<img class='crest' src='" + esc(crestUrl(t)) + "' width='18' height='18' alt=''>" : "") + esc(t) + "</a></td>" +
        keys.map(function (k, i) {
          var r = rank(t, k), v = val(t, k);
          if (r == null) return "<td class='cmp-c'>–</td>";
          var tip = t + " · " + BY[k].en + ": " + fmt(k, v) + " " + BY[k].uen + " · league avg " + fmt(k, TP.league[k]) + " · rank " + r + "/" + n;
          var tt = (r - 1) / Math.max(1, n - 1), ink = BY[k].dir === "n" ? tt < 0.3 : tt < 0.22;   // dark digits on the brightest fills
          return "<td class='cmp-c" + (i && BY[keys[i - 1]].g !== BY[k].g ? " gstart" : "") + (ink ? " ink" : "") + "' style='background:" + cellBg(k, r, n) + "' data-tip='" + esc(tip) + "'>" + r + "</td>";
        }).join("") + "</tr>";
    }).join("") + "</tbody>";
    var host = document.getElementById("cmpGrid");
    host.innerHTML = "<table class='rank cmp-grid'>" + head + body + "</table>";
    host.querySelectorAll("th.cmp-k").forEach(function (th) {
      th.addEventListener("click", function () {
        var k = th.getAttribute("data-k");
        if (sortKey === k) sortDir = -sortDir; else { sortKey = k; sortDir = 1; }
        stripKey = k; document.getElementById("stripSel").value = k;
        renderGrid(); renderStrip();
      });
    });
  }

  /* ---------- 2 · one metric, every club ---------- */
  function fillSelect(sel, keys, cur) {
    var byG = {};
    keys.forEach(function (k) { (byG[BY[k].g] = byG[BY[k].g] || []).push(k); });
    sel.innerHTML = Object.keys(G).filter(function (g) { return byG[g]; }).map(function (g) {
      return "<optgroup label='" + esc(he() ? G[g][1] : G[g][0]) + "'>" + byG[g].map(function (k) {
        return "<option value='" + k + "'" + (k === cur ? " selected" : "") + ">" + esc(label(k)) + "</option>";
      }).join("") + "</optgroup>";
    }).join("");
  }
  function renderStrip() {
    var k = stripKey, list = teams().filter(function (t) { return val(t, k) != null; });
    var W = 1000, H = 230, padL = 40, padR = 40, mid = 118, S = 30;
    var vs = list.map(function (t) { return val(t, k); }).concat([TP.league[k]]);
    var lo = Math.min.apply(null, vs), hi = Math.max.apply(null, vs), pad = (hi - lo) * 0.06 || 1;
    lo -= pad; hi += pad;
    // "better" always to the right: flip the axis for lower-is-better metrics
    var flip = BY[k].dir === "lo";
    function X(v) { var f = (v - lo) / (hi - lo); return padL + (flip ? 1 - f : f) * (W - padL - padR); }
    var pts = list.map(function (t) { return { t: t, v: val(t, k), x: X(val(t, k)) }; }).sort(function (a, b) { return a.x - b.x; });
    // beeswarm-ish dodge: alternate above / below the axis, step out until free
    var placed = [];
    pts.forEach(function (p) {
      for (var lane = 0; lane < 8; lane++) {
        var off = lane === 0 ? 0 : (lane % 2 ? -1 : 1) * Math.ceil(lane / 2) * (S + 4);
        var clash = placed.some(function (q) { return q.off === off && Math.abs(q.x - p.x) < S + 2; });
        if (!clash) { p.off = off; break; }
      }
      placed.push(p);
    });
    var avgX = X(TP.league[k]);
    var g = "<line x1='" + padL + "' y1='" + mid + "' x2='" + (W - padR) + "' y2='" + mid + "' class='cmp-axis'/>" +
      "<line x1='" + avgX + "' y1='14' x2='" + avgX + "' y2='" + (H - 26) + "' class='cmp-avg'/>" +
      "<text x='" + avgX + "' y='10' class='cmp-lab mid'>" + (he() ? "ממוצע ליגה " : "league avg ") + fmt(k, TP.league[k]) + "</text>";
    pts.forEach(function (p) {
      var y = mid + p.off, r = rank(p.t, k);
      var tip = p.t + " · " + fmt(k, p.v) + " " + BY[k].uen + " · rank " + r + "/" + TP.n;
      g += "<a href='" + teamUrl(p.t) + "'><g class='cmp-crest' data-tip='" + esc(tip) + "'>" +
        (p.off ? "<line x1='" + p.x + "' y1='" + mid + "' x2='" + p.x + "' y2='" + y + "' class='cmp-stem'/>" : "") +
        "<circle cx='" + p.x + "' cy='" + y + "' r='" + (S / 2 + 1) + "' class='cmp-dot" + (BY[k].dir === "n" ? "" : r <= 3 ? " top" : r >= TP.n - 2 ? " bot" : "") + "'/>" +
        (crestUrl(p.t) ? "<image href='" + esc(crestUrl(p.t)) + "' x='" + (p.x - S / 2 + 3) + "' y='" + (y - S / 2 + 3) + "' width='" + (S - 6) + "' height='" + (S - 6) + "'/>" : "") +
        "</g></a>";
    });
    var lowEn = BY[k].dir === "n" ? "lower" : "worse", hiEn = BY[k].dir === "n" ? "higher" : "better";
    var lowHe = BY[k].dir === "n" ? "נמוך" : "חלש", hiHe = BY[k].dir === "n" ? "גבוה" : "טוב";
    g += "<text x='" + padL + "' y='" + (H - 6) + "' class='cmp-lab'>← " + esc(he() ? lowHe : lowEn) + "</text>" +
      "<text x='" + (W - padR) + "' y='" + (H - 6) + "' class='cmp-lab end'>" + esc(he() ? hiHe : hiEn) + " →</text>";
    document.getElementById("cmpStrip").innerHTML =
      "<div class='cmp-strip-h'><b>" + esc(label(k)) + "</b> <span>" + esc(he() ? BY[k].uhe : BY[k].uen) + "</span></div>" +
      "<svg viewBox='0 0 " + W + " " + H + "' class='cmp-svg'>" + g + "</svg>";
  }

  /* ---------- 3 · style map ---------- */
  // q: quadrant names in the order top-right, top-left, bottom-right, bottom-left (better = right / up)
  var PRESETS = [
    { id: "ad", en: "Attack v defence", he: "התקפה מול הגנה", x: "xg", y: "xga",
      q: [["Dominant", "שולטת"], ["Solid but blunt", "יציבה אבל עקרה"], ["Open games", "משחקים פתוחים"], ["In trouble", "בצרות"]] },
    { id: "pr", en: "Pressing", he: "לחץ", x: "block", y: "ppda",
      q: [["High press", "לחץ גבוה"], ["Press from deep", "לוחצת מעומק"], ["Passive high line", "קו גבוה פסיבי"], ["Low block", "בלוק נמוך"]] },
    { id: "pd", en: "Possession v direct", he: "החזקה מול ישירות", x: "poss", y: "long",
      q: [["Control but go long", "שליטה עם כדורים ארוכים"], ["Direct", "ישירה"], ["Patient possession", "החזקה סבלנית"], ["Short, little ball", "קצרה, מעט כדור"]] },
    { id: "bu", en: "Build-up", he: "בנייה מאחור", x: "gkShort", y: "tilt",
      q: [["Build short, live high", "בונה קצר, חיה גבוה"], ["Go long, still dominate", "ארוך אבל שולטת"], ["Build short, pinned back", "בונה קצר, נדחקת לאחור"], ["Long and pinned", "ארוך ונדחקת"]] }
  ];
  var preset = "ad";
  function renderMap() {
    var W = 980, H = 600, pl = 64, pr = 30, pt = 30, pb = 56, S = 34;
    var list = teams().filter(function (t) { return val(t, mapX) != null && val(t, mapY) != null; });
    function scale(k, len, a0) {
      var vs = list.map(function (t) { return val(t, k); }).concat([TP.league[k]]);
      var lo = Math.min.apply(null, vs), hi = Math.max.apply(null, vs), pad = (hi - lo) * 0.08 || 1;
      lo -= pad; hi += pad;
      var flip = BY[k].dir === "lo";   // better is always right / up
      return function (v) { var f = (v - lo) / (hi - lo); return a0 + (flip ? 1 - f : f) * len; };
    }
    var X = scale(mapX, W - pl - pr, pl), Yr = scale(mapY, H - pt - pb, 0);
    function Y(v) { return H - pb - Yr(v); }
    var ax = X(TP.league[mapX]), ay = Y(TP.league[mapY]);
    var g = "<rect x='" + pl + "' y='" + pt + "' width='" + (W - pl - pr) + "' height='" + (H - pt - pb) + "' class='cmp-frame'/>" +
      "<line x1='" + ax + "' y1='" + pt + "' x2='" + ax + "' y2='" + (H - pb) + "' class='cmp-avg'/>" +
      "<line x1='" + pl + "' y1='" + ay + "' x2='" + (W - pr) + "' y2='" + ay + "' class='cmp-avg'/>";
    var P = PRESETS.filter(function (p) { return p.id === preset && p.x === mapX && p.y === mapY; })[0];
    if (P) {
      var q = P.q, L = function (i) { return esc(he() ? q[i][1] : q[i][0]); };
      g += "<text x='" + (W - pr - 10) + "' y='" + (pt + 22) + "' class='cmp-quad end'>" + L(0) + "</text>" +
        "<text x='" + (pl + 10) + "' y='" + (pt + 22) + "' class='cmp-quad'>" + L(1) + "</text>" +
        "<text x='" + (W - pr - 10) + "' y='" + (H - pb - 12) + "' class='cmp-quad end'>" + L(2) + "</text>" +
        "<text x='" + (pl + 10) + "' y='" + (H - pb - 12) + "' class='cmp-quad'>" + L(3) + "</text>";
    }
    list.forEach(function (t) {
      var x = X(val(t, mapX)), y = Y(val(t, mapY));
      var tip = t + " · " + BY[mapX].en + " " + fmt(mapX, val(t, mapX)) + " · " + BY[mapY].en + " " + fmt(mapY, val(t, mapY));
      g += "<a href='" + teamUrl(t) + "'><g class='cmp-crest' data-tip='" + esc(tip) + "'>" +
        "<circle cx='" + x + "' cy='" + y + "' r='" + (S / 2) + "' class='cmp-dot'/>" +
        (crestUrl(t) ? "<image href='" + esc(crestUrl(t)) + "' x='" + (x - S / 2 + 4) + "' y='" + (y - S / 2 + 4) + "' width='" + (S - 8) + "' height='" + (S - 8) + "'/>" : "") + "</g></a>";
    });
    function axisName(k, dirWord) { return esc(label(k)) + (BY[k].dir === "lo" ? (he() ? " (הפוך: טוב = " + dirWord.he + ")" : " (flipped: better = " + dirWord.en + ")") : ""); }
    g += "<text x='" + (W - pr) + "' y='" + (H - 18) + "' class='cmp-axlab end'>" + axisName(mapX, { en: "right", he: "ימינה" }) + " →</text>" +
      "<text transform='translate(20," + pt + ") rotate(-90)' class='cmp-axlab end'>" + axisName(mapY, { en: "up", he: "למעלה" }) + " →</text>" +
      "<text x='" + (ax + 4) + "' y='" + (H - pb + 16) + "' class='cmp-lab'>" + (he() ? "ממוצע " : "avg ") + fmt(mapX, TP.league[mapX]) + "</text>" +
      "<text x='" + (pl - 6) + "' y='" + (ay - 4) + "' class='cmp-lab end'>" + fmt(mapY, TP.league[mapY]) + "</text>";
    document.getElementById("cmpMap").innerHTML = "<svg viewBox='0 0 " + W + " " + H + "' class='cmp-svg'>" + g + "</svg>";
    document.querySelectorAll("#mapPresets .seg-btn").forEach(function (b) { b.classList.toggle("active", b.getAttribute("data-p") === preset && !!P); });
  }

  /* ---------- 4 · position race ---------- */
  function renderRace() {
    var ms = (D.matches || []).filter(function (m) { return m.played && m.matchday; });
    // the last "real" matchday = the latest one with at least half its games played; games brought
    // forward from later rounds (e.g. Supercopa reschedules) count in that last column, so the
    // final positions still match the table
    var perMd = {}; ms.forEach(function (m) { perMd[m.matchday] = (perMd[m.matchday] || 0) + 1; });
    var half = Math.max(1, Math.floor(((D.standings || []).length || 20) / 4));
    var maxMd = Object.keys(perMd).reduce(function (a, k) { return perMd[k] >= half ? Math.max(a, +k) : a; }, 0);
    if (!maxMd) { document.getElementById("cmpRace").innerHTML = "<div class='empty'>" + bi("No matchdays yet", "עדיין אין מחזורים") + "</div>"; return; }
    var all = (D.standings || []).map(function (s) { return s.team; });
    var acc = {}; all.forEach(function (t) { acc[t] = { p: 0, gd: 0, gf: 0 }; });
    var pos = {}; all.forEach(function (t) { pos[t] = []; });
    for (var md = 1; md <= maxMd; md++) {
      ms.forEach(function (m) {
        if ((md < maxMd ? m.matchday !== md : m.matchday < maxMd) || !acc[m.home] || !acc[m.away]) return;
        var h = acc[m.home], a = acc[m.away];
        h.gf += m.hs; a.gf += m.as; h.gd += m.hs - m.as; a.gd += m.as - m.hs;
        if (m.hs > m.as) h.p += 3; else if (m.hs < m.as) a.p += 3; else { h.p++; a.p++; }
      });
      all.slice().sort(function (x, y) { var X = acc[x], Y = acc[y]; return Y.p - X.p || Y.gd - X.gd || Y.gf - X.gf || x.localeCompare(y); })
        .forEach(function (t, i) { pos[t].push(i + 1); });
    }
    var n = all.length, W = 1000, pl = 34, pr = 190, pt = 16, rowH = 24, H = pt + rowH * (n - 1) + 40;
    function X(md) { return pl + (maxMd === 1 ? 0 : (md - 1) / (maxMd - 1)) * (W - pl - pr); }
    function Y(p) { return pt + (p - 1) * rowH; }
    var g = "";
    for (var p = 1; p <= n; p++) g += "<text x='" + (pl - 10) + "' y='" + (Y(p) + 4) + "' class='cmp-lab end'>" + p + "</text>";
    for (md = 1; md <= maxMd; md++) if (md === 1 || md % 5 === 0 || md === maxMd) g += "<text x='" + X(md) + "' y='" + (H - 12) + "' class='cmp-lab mid'>" + md + "</text>";
    // zones: UCL (1-4) and relegation (18-20)
    g = "<rect x='" + pl + "' y='" + (Y(1) - rowH / 2) + "' width='" + (W - pl - pr) + "' height='" + rowH * 4 + "' class='cmp-zone ucl'/>" +
      "<rect x='" + pl + "' y='" + (Y(n - 2) - rowH / 2) + "' width='" + (W - pl - pr) + "' height='" + rowH * 3 + "' class='cmp-zone rel'/>" + g;
    all.forEach(function (t) {
      var col = teamColour(t), d = pos[t].map(function (p, i) { return (i ? "L" : "M") + X(i + 1).toFixed(1) + " " + Y(p); }).join(" ");
      var fin = pos[t][pos[t].length - 1];
      g += "<g class='cmp-line' data-team='" + esc(t) + "' data-tip='" + esc(t + " · now " + fin + " · best " + Math.min.apply(null, pos[t]) + " · worst " + Math.max.apply(null, pos[t])) + "'>" +
        "<path d='" + d + "' stroke='" + col + "'/>" +
        "<circle cx='" + X(maxMd) + "' cy='" + Y(fin) + "' r='4' fill='" + col + "'/>" +
        (crestUrl(t) ? "<image href='" + esc(crestUrl(t)) + "' x='" + (X(maxMd) + 12) + "' y='" + (Y(fin) - 9) + "' width='18' height='18'/>" : "") +
        "<text x='" + (X(maxMd) + 36) + "' y='" + (Y(fin) + 4) + "' class='cmp-rname'>" + esc(t) + "</text></g>";
    });
    g += "<text x='" + (pl + (W - pl - pr) / 2) + "' y='" + (H) + "' class='cmp-lab mid'>" + (he() ? "מחזור" : "matchday") + "</text>";
    var host = document.getElementById("cmpRace");
    host.innerHTML = "<svg viewBox='0 0 " + W + " " + (H + 4) + "' class='cmp-svg cmp-race'>" + g + "</svg>";
    var svg = host.querySelector("svg");
    host.querySelectorAll(".cmp-line").forEach(function (el) {
      el.addEventListener("pointerenter", function () { svg.classList.add("focus"); el.classList.add("hot"); el.parentNode.appendChild(el); });
      el.addEventListener("pointerleave", function () { svg.classList.remove("focus"); el.classList.remove("hot"); });
    });
  }

  /* ---------- 5 · club v club ---------- */
  var vsA = null, vsB = null;
  function renderVs() {
    var list = (D.standings || []).map(function (s) { return s.team; }).filter(function (t) { return TP.teams[t]; });
    if (!vsA || !TP.teams[vsA]) vsA = list[0];
    if (!vsB || !TP.teams[vsB] || vsB === vsA) vsB = list[1] === vsA ? list[0] : list[1];
    ["vsA", "vsB"].forEach(function (id) {
      var sel = document.getElementById(id), cur = id === "vsA" ? vsA : vsB;
      sel.innerHTML = list.map(function (t) { return "<option" + (t === cur ? " selected" : "") + ">" + esc(t) + "</option>"; }).join("");
    });
    var n = TP.n, keys = avail(), winsA = 0, winsB = 0, rows = "", lastG = null;
    keys.forEach(function (k) {
      if (BY[k].g !== lastG) { lastG = BY[k].g; rows += "<div class='vs-g'>" + bi(G[lastG][0], G[lastG][1]) + "</div>"; }
      var ra = rank(vsA, k), rb = rank(vsB, k);
      if (ra == null || rb == null) return;
      // bar length = how far up the league the club sits (rank 1 = full bar)
      var pa = (n - ra) / (n - 1) * 100, pb = (n - rb) / (n - 1) * 100, neutral = BY[k].dir === "n";
      var tie = fmt(k, val(vsA, k)) === fmt(k, val(vsB, k));   // equal as shown: no winner on a tie-break
      var wa = !neutral && !tie && ra < rb, wb = !neutral && !tie && rb < ra;
      if (wa) winsA++; if (wb) winsB++;
      rows += "<div class='vs-row" + (neutral ? " neutral" : "") + "'>" +
        "<span class='vs-v a" + (wa ? " win" : "") + "'>" + fmt(k, val(vsA, k)) + "</span>" +
        "<div class='vs-bar a'><i style='width:" + pa.toFixed(0) + "%'" + (wa ? " class='win'" : "") + "></i></div>" +
        "<span class='vs-k' data-tip='" + esc(BY[k].en + " · " + BY[k].uen + " · ranks " + ra + " v " + rb) + "'>" + bi(BY[k].en, BY[k].he) + "</span>" +
        "<div class='vs-bar b'><i style='width:" + pb.toFixed(0) + "%'" + (wb ? " class='win'" : "") + "></i></div>" +
        "<span class='vs-v b" + (wb ? " win" : "") + "'>" + fmt(k, val(vsB, k)) + "</span></div>";
    });
    var head = "<div class='vs-head'><div class='vs-team'>" + (crestUrl(vsA) ? "<img src='" + esc(crestUrl(vsA)) + "' width='40' height='40' alt=''>" : "") +
      "<b>" + esc(vsA) + "</b><span>" + winsA + " " + bi("metrics ahead", "מדדים ביתרון") + "</span></div>" +
      "<div class='vs-mid'>" + bi("VS", "מול") + "</div>" +
      "<div class='vs-team b'>" + (crestUrl(vsB) ? "<img src='" + esc(crestUrl(vsB)) + "' width='40' height='40' alt=''>" : "") +
      "<b>" + esc(vsB) + "</b><span>" + winsB + " " + bi("metrics ahead", "מדדים ביתרון") + "</span></div></div>";
    document.getElementById("cmpVs").innerHTML = head + "<div class='vs-rows'>" + rows + "</div>";
  }

  /* ---------- shared mini pitch (horizontal, attacking right; y 100 = the club's left = top) ---------- */
  function miniPitch(inner) {
    return "<svg viewBox='0 0 105 68' class='mini-pitch'><rect x='0' y='0' width='105' height='68' class='tp-turf'/>" +
      "<rect x='.5' y='.5' width='104' height='67' class='tp-ln'/><line x1='52.5' y1='0' x2='52.5' y2='68' class='tp-ln'/>" +
      "<circle cx='52.5' cy='34' r='9.15' class='tp-ln'/><rect x='.5' y='13.85' width='16.5' height='40.3' class='tp-ln'/>" +
      "<rect x='88' y='13.85' width='16.5' height='40.3' class='tp-ln'/>" + inner + "</svg>";
  }
  function miniCard(t, sub, svg) {
    return "<a class='mini-card' href='" + teamUrl(t) + "'><div class='mini-h'>" +
      (crestUrl(t) ? "<img src='" + esc(crestUrl(t)) + "' width='20' height='20' alt=''>" : "") + "<b>" + esc(t) + "</b><span>" + sub + "</span></div>" + svg + "</a>";
  }

  /* ---------- 6 · where they win the ball ---------- */
  var winMode = "rel", lossMode = "rel";
  function renderWins() {
    heatMaps({ host: "cmpWins", field: "winGrid", mode: winMode, hot: "215,255,58", sort: function (a, b) { return (val(b, "block") || 0) - (val(a, "block") || 0); },
      sub: function (t) { return fmt("block", val(t, "block")); }, line: function (t) { return val(t, "block"); } });
  }
  function renderLosses() {
    heatMaps({ host: "cmpLosses", field: "lossGrid", mode: lossMode, hot: "255,42,77", sort: function (a, b) { return (val(a, "ownLoss") || 0) - (val(b, "ownLoss") || 0); },
      sub: function (t) { return fmt("ownLoss", val(t, "ownLoss")) + (he() ? " בשליש שלה" : " in own third"); }, line: function () { return 33.3; } });
  }
  function heatMaps(o) {
    var gx = (TP.grid || [12, 8])[0], gy = (TP.grid || [12, 8])[1];
    var list = teams().filter(function (t) { return TP.teams[t][o.field]; });
    if (!list.length) { document.getElementById(o.host).innerHTML = "<div class='empty'>" + bi("No raw event data for this season", "אין נתוני אירועים גולמיים לעונה הזו") + "</div>"; return; }
    var share = {}, lg = new Array(gx * gy).fill(0);
    list.forEach(function (t) {
      var raw = TP.teams[t][o.field], g = raw.map(function (_, i) {
        // 3x3 smoothing (centre 4, sides 2, corners 1): a season is ~400 ball wins over 96 cells, raw cells are noise
        var cx = i % gx, cy = Math.floor(i / gx), s = 0, w = 0;
        for (var dy = -1; dy <= 1; dy++) for (var dx = -1; dx <= 1; dx++) {
          var x = cx + dx, y = cy + dy;
          if (x < 0 || y < 0 || x >= gx || y >= gy) continue;
          var k = (dx ? 1 : 2) * (dy ? 1 : 2); s += raw[y * gx + x] * k; w += k;
        }
        return s / w;
      }), tot = g.reduce(function (a, b) { return a + b; }, 0) || 1;
      share[t] = g.map(function (v) { return v / tot; });
      share[t].forEach(function (v, i) { lg[i] += v / list.length; });
    });
    var maxAbs = 0, maxRel = 0;
    list.forEach(function (t) { share[t].forEach(function (v, i) { maxAbs = Math.max(maxAbs, v); maxRel = Math.max(maxRel, Math.abs(v - lg[i])); }); });
    list.sort(o.sort);
    var cw = 105 / gx, ch = 68 / gy;
    document.getElementById(o.host).innerHTML = list.map(function (t) {
      var cells = share[t].map(function (v, i) {
        var cx = (i % gx) * cw, cy = 68 - (Math.floor(i / gx) + 1) * ch, fill;
        if (o.mode === "abs") fill = "rgba(" + o.hot + "," + (v / maxAbs * 0.9).toFixed(2) + ")";
        else { var d = (v - lg[i]) / maxRel; fill = d > 0 ? "rgba(" + o.hot + "," + (d * 0.95).toFixed(2) + ")" : "rgba(159,208,255," + (-d * 0.8).toFixed(2) + ")"; }
        return "<rect x='" + cx.toFixed(2) + "' y='" + cy.toFixed(2) + "' width='" + cw.toFixed(2) + "' height='" + ch.toFixed(2) + "' fill='" + fill + "'/>";
      }).join("");
      var b = o.line(t);
      var line = b != null ? "<line x1='" + (b * 1.05).toFixed(1) + "' y1='0' x2='" + (b * 1.05).toFixed(1) + "' y2='68' class='mini-block'/>" : "";
      return miniCard(t, o.sub(t), miniPitch(cells + line));
    }).join("");
  }

  /* ---------- 7 · pass networks ---------- */
  function renderNets() {
    var list = (D.standings || []).map(function (s) { return s.team; }).filter(function (t) { return TP.teams[t] && TP.teams[t].net && TP.teams[t].net.nodes.length; });
    var maxE = 1, maxN = 1;
    list.forEach(function (t) { var N = TP.teams[t].net; N.edges.forEach(function (e) { maxE = Math.max(maxE, e[2]); }); N.nodes.forEach(function (nd) { maxN = Math.max(maxN, nd[2]); }); });
    function P(ap) { return [ap[0] * 1.05, (100 - ap[1]) * 0.68]; }
    document.getElementById("cmpNets").innerHTML = list.map(function (t) {
      var N = TP.teams[t].net, g = "", tot = 0;
      N.edges.slice().reverse().forEach(function (e) {
        var a = P(N.nodes[e[0]][1]), b = P(N.nodes[e[1]][1]);
        tot += e[2];
        g += "<line x1='" + a[0].toFixed(1) + "' y1='" + a[1].toFixed(1) + "' x2='" + b[0].toFixed(1) + "' y2='" + b[1].toFixed(1) +
          "' class='net-e' style='stroke-width:" + (0.3 + e[2] / maxE * 2.6).toFixed(2) + ";opacity:" + (0.25 + e[2] / maxE * 0.7).toFixed(2) + "'><title>" +
          esc(N.nodes[e[0]][0] + " ↔ " + N.nodes[e[1]][0] + ": " + e[2] + " / game") + "</title></line>";
      });
      N.nodes.forEach(function (nd) {
        var p = P(nd[1]), r = 1.6 + nd[2] / maxN * 2.6, last = nd[0].split(" ").slice(-1)[0];
        g += "<g><title>" + esc(nd[0] + " · " + nd[3] + " · " + nd[2] + " passes / game") + "</title><circle cx='" + p[0].toFixed(1) + "' cy='" + p[1].toFixed(1) + "' r='" + r.toFixed(2) + "' class='net-n'/>" +
          "<text x='" + p[0].toFixed(1) + "' y='" + (p[1] - r - 0.8).toFixed(1) + "' class='net-t'>" + esc(last) + "</text></g>";
      });
      return miniCard(t, Math.round(tot) + (he() ? " למשחק" : " / game"), miniPitch(g));
    }).join("");
  }

  /* ---------- 8 · form: rolling xG for / against ---------- */
  function renderForm() {
    var R = 5, list = (D.standings || []).map(function (s) { return s.team; });
    var games = {}; list.forEach(function (t) { games[t] = []; });
    (D.matches || []).filter(function (m) { return m.played && m.xg_home != null; })
      .sort(function (a, b) { return String(a.kickoff || a.date).localeCompare(String(b.kickoff || b.date)); })
      .forEach(function (m) {
        if (games[m.home]) games[m.home].push([m.xg_home, m.xg_away, m.hs > m.as ? "W" : m.hs < m.as ? "L" : "D"]);
        if (games[m.away]) games[m.away].push([m.xg_away, m.xg_home, m.as > m.hs ? "W" : m.as < m.hs ? "L" : "D"]);
      });
    var maxV = 0.5, maxG = 1;
    function roll(arr, j) { var s = 0, c = 0; for (var i = Math.max(0, j - R + 1); i <= j; i++) { s += arr[i]; c++; } return s / c; }
    var series = {};
    list.forEach(function (t) {
      var f = games[t].map(function (g) { return g[0]; }), a = games[t].map(function (g) { return g[1]; });
      series[t] = { f: f.map(function (_, j) { return roll(f, j); }), a: a.map(function (_, j) { return roll(a, j); }), r: games[t].map(function (g) { return g[2]; }) };
      series[t].f.concat(series[t].a).forEach(function (v) { maxV = Math.max(maxV, v); });
      maxG = Math.max(maxG, f.length);
    });
    var W = 105, H = 50;
    function X(i) { return 2 + (maxG === 1 ? 0 : i / (maxG - 1)) * (W - 4); }
    function Y(v) { return H - 8 - v / maxV * (H - 14); }
    document.getElementById("cmpForm").innerHTML = list.map(function (t) {
      var S = series[t]; if (!S.f.length) return "";
      var pf = S.f.map(function (v, i) { return X(i).toFixed(1) + "," + Y(v).toFixed(1); }), pa = S.a.map(function (v, i) { return X(i).toFixed(1) + "," + Y(v).toFixed(1); });
      var res = S.r.map(function (r, i) { return "<rect x='" + (X(i) - 1).toFixed(1) + "' y='" + (H - 4) + "' width='2' height='3' class='fr " + r.toLowerCase() + "'/>"; }).join("");
      var last = S.f.length - 1, diff = S.f[last] - S.a[last];
      var svg = "<svg viewBox='0 0 " + W + " " + H + "' class='mini-form'>" +
        "<polyline points='" + pa.join(" ") + "' class='ff-a'/><polyline points='" + pf.join(" ") + "' class='ff-f'/>" + res + "</svg>";
      return miniCard(t, (diff >= 0 ? "+" : "") + diff.toFixed(2), svg);
    }).join("");
  }


  /* ---------- 9 · game state: how they play when leading / level / trailing ---------- */
  function renderState() {
    var list = (D.standings || []).map(function (s) { return s.team; }).filter(function (t) { return TP.teams[t] && TP.teams[t].gameState; });
    var S = [["lead", "Leading", "ביתרון"], ["level", "Level", "בתיקו"], ["trail", "Trailing", "בפיגור"]];
    var maxV = 0.5;
    list.forEach(function (t) { S.forEach(function (st) { var g = TP.teams[t].gameState[st[0]]; if (g[1] != null) maxV = Math.max(maxV, g[1], g[2]); }); });
    var head = "<div class='gs-row gs-head'><span></span>" + S.map(function (st) { return "<span class='gs-h'>" + bi(st[1], st[2]) + "</span>"; }).join("") + "</div>";
    var rows = list.map(function (t) {
      var G2 = TP.teams[t].gameState, tot = S.reduce(function (a, st) { return a + G2[st[0]][0]; }, 0) || 1;
      return "<div class='gs-row'><a class='gs-team' href='" + teamUrl(t) + "'>" + (crestUrl(t) ? "<img src='" + esc(crestUrl(t)) + "' width='16' height='16' alt=''>" : "") + esc(t) + "</a>" +
        S.map(function (st) {
          var g = G2[st[0]], pct = Math.round(g[0] / tot * 100);
          if (g[1] == null) return "<span class='gs-cell empty'><em>" + pct + "%</em></span>";
          var tip = t + " · " + st[1] + " " + g[0] + " min (" + pct + "%) · xG for " + g[1].toFixed(2) + " / 90 · xG against " + g[2].toFixed(2) + " / 90";
          return "<span class='gs-cell' data-tip='" + esc(tip) + "'><span class='gs-track'><i class='gs-a' style='width:" + (g[2] / maxV * 50).toFixed(1) + "%'></i><i class='gs-f' style='width:" + (g[1] / maxV * 50).toFixed(1) + "%'></i></span>" +
            "<b class='gs-d " + (g[1] >= g[2] ? "pos" : "neg") + "'>" + (g[1] - g[2] >= 0 ? "+" : "") + (g[1] - g[2]).toFixed(1) + "</b><em>" + pct + "%</em></span>";
        }).join("") + "</div>";
    }).join("");
    document.getElementById("cmpState").innerHTML = head + rows;
  }

  /* ---------- 11 · pass sonar ---------- */
  function renderSonar() {
    var list = (D.standings || []).map(function (s) { return s.team; }).filter(function (t) { return TP.teams[t] && TP.teams[t].sonar; });
    var maxS = 1;
    list.forEach(function (t) { TP.teams[t].sonar.forEach(function (b) { maxS = Math.max(maxS, b[0]); }); });
    var n = 16, step = 2 * Math.PI / n;
    function colour(len) {   // short = pale blue, long = lime
      var f = Math.max(0, Math.min(1, (len - 10) / 22));
      return "rgb(" + Math.round(159 + (215 - 159) * f) + "," + Math.round(208 + (255 - 208) * f) + "," + Math.round(255 + (58 - 255) * f) + ")";
    }
    document.getElementById("cmpSonar").innerHTML = list.map(function (t) {
      var son = TP.teams[t].sonar, g = "<circle cx='50' cy='50' r='44' class='son-ring'/><circle cx='50' cy='50' r='22' class='son-ring'/>" +
        "<line x1='50' y1='4' x2='50' y2='96' class='son-ring'/><line x1='4' y1='50' x2='96' y2='50' class='son-ring'/>";
      son.forEach(function (b, i) {
        // bin 0 = straight at goal (drawn up), angles grow towards the club's left (drawn left)
        // linear radius: the clubs differ by a few points per direction, a sqrt scale hides it
        var r = (b[0] / maxS) * 44, a0 = i * step - step / 2 + 0.03, a1 = i * step + step / 2 - 0.03;
        function pt(a) { return (50 - Math.sin(a) * r).toFixed(2) + "," + (50 - Math.cos(a) * r).toFixed(2); }
        g += "<path d='M50,50 L" + pt(a0) + " A" + r.toFixed(2) + "," + r.toFixed(2) + " 0 0 0 " + pt(a1) + " Z' fill='" + colour(b[1]) + "' class='son-w'><title>" +
          esc(b[0].toFixed(1) + "% of passes · avg " + b[1] + " m · " + b[2] + "% completed") + "</title></path>";
      });
      g += "<text x='50' y='3.2' class='son-lab'>" + (he() ? "↑ שער" : "↑ goal") + "</text>";
      var fwd = son[0][0] + son[1][0] + son[15][0];
      return miniCard(t, Math.round(fwd) + (he() ? "% קדימה" : "% forward"), "<svg viewBox='0 -2 100 100' class='mini-sonar'>" + g + "</svg>");
    }).join("");
  }

  /* ---------- 12 · goal dependence ---------- */
  function renderDepend() {
    var P = (window.LL_PLAYERS || {})[season] || [];
    if (!Array.isArray(P)) P = Object.keys(P).map(function (k) { return P[k]; });
    var by = {};
    P.forEach(function (p) { if (p.g > 0 && p.team) (by[p.team] = by[p.team] || []).push(p); });
    var list = Object.keys(by).filter(function (t) { return TP.teams[t]; }).map(function (t) {
      var ps = by[t].sort(function (a, b) { return b.g - a.g; }), tot = ps.reduce(function (a, p) { return a + p.g; }, 0);
      return { t: t, ps: ps, tot: tot, top: ps[0].g / tot };
    }).sort(function (a, b) { return b.top - a.top; });
    var cols = ["#d7ff3a", "#9fd0ff", "#ffb020", "#c58cff"];
    document.getElementById("cmpDepend").innerHTML = list.map(function (r) {
      var segs = r.ps.slice(0, 4).map(function (p, i) {
        return "<i style='width:" + (p.g / r.tot * 100).toFixed(1) + "%;background:" + cols[i] + "' data-tip='" + esc(p.name + " · " + p.g + " of " + r.tot + " goals") + "'></i>";
      }).join("");
      var rest = r.ps.slice(4).reduce(function (a, p) { return a + p.g; }, 0);
      if (rest) segs += "<i class='dp-rest' style='width:" + (rest / r.tot * 100).toFixed(1) + "%' data-tip='" + esc((r.ps.length - 4) + " others · " + rest + " goals") + "'></i>";
      return "<div class='dp-row'><a class='gs-team' href='" + teamUrl(r.t) + "'>" + (crestUrl(r.t) ? "<img src='" + esc(crestUrl(r.t)) + "' width='16' height='16' alt=''>" : "") + esc(r.t) + "</a>" +
        "<div class='dp-bar'>" + segs + "</div><span class='dp-top'><b>" + Math.round(r.top * 100) + "%</b> " + esc(r.ps[0].name) + "</span>" +
        "<span class='dp-n'>" + r.ps.length + " " + (he() ? "כובשים" : "scorers") + "</span></div>";
    }).join("");
  }

  /* ---------- 13 · set pieces (from LL_SHOTS: corners, free kicks and other set plays; penalties apart) ---------- */
  var spSort = "diff";
  function renderSetPieces() {
    var S = (window.LL_SHOTS || {})[season] || [], SP = { "Corner": 1, "Set Piece": 1, "Free Kick": 1 }, T = {};
    function rec(t) { return T[t] = T[t] || { f: [0, 0, 0], a: [0, 0, 0], pen: [0, 0], np: 0 }; }
    S.forEach(function (x) {
      if (!x.t || !x.o) return;
      var f = rec(x.t), a = rec(x.o);
      if (x.s === "Penalty") { f.pen[0]++; f.pen[1] += x.g ? 1 : 0; return; }
      f.np += x.xg || 0;
      if (!SP[x.s]) return;
      f.f[0]++; f.f[1] += x.xg || 0; f.f[2] += x.g ? 1 : 0;
      a.a[0]++; a.a[1] += x.xg || 0; a.a[2] += x.g ? 1 : 0;
    });
    var list = Object.keys(T).filter(function (t) { return TP.teams[t] && TP.teams[t].mp; }).map(function (t) {
      var r = T[t], n = TP.teams[t].mp;
      return { t: t, n: n, xf: r.f[1] / n, xa: r.a[1] / n, gf: r.f[2], ga: r.a[2], sf: r.f[0], sa: r.a[0], share: r.np ? r.f[1] / r.np * 100 : 0, pen: r.pen };
    });
    if (!list.length) { document.getElementById("cmpSet").innerHTML = "<div class='empty'>" + bi("No shot data for this season", "אין נתוני בעיטות לעונה הזו") + "</div>"; return; }
    var key = { diff: function (r) { return r.xf - r.xa; }, att: function (r) { return r.xf; }, def: function (r) { return -r.xa; } }[spSort];
    list.sort(function (a, b) { return key(b) - key(a); });
    var mx = Math.max.apply(null, list.map(function (r) { return Math.max(r.xf, r.xa); })) || 1;
    var seg = "<div class='seg' role='group' id='spSort'>" + [["diff", "Difference", "הפרש"], ["att", "Attacking", "התקפה"], ["def", "Defending", "הגנה"]].map(function (o) {
      return "<button class='seg-btn" + (spSort === o[0] ? " active" : "") + "' data-s='" + o[0] + "'>" + bi(o[1], o[2]) + "</button>"; }).join("") + "</div>";
    var head = "<div class='sp-row sp-head'><span></span><span>" + bi("xG against / game", "xG נגד למשחק") + "</span><span>" + bi("xG for / game", "xG בעד למשחק") + "</span><span>" + bi("goals", "שערים") + "</span><span>" + bi("share", "נתח") + "</span></div>";
    var rows = list.map(function (r) {
      var d = r.xf - r.xa;
      return "<div class='sp-row'><a class='gs-team' href='" + teamUrl(r.t) + "'>" + (crestUrl(r.t) ? "<img src='" + esc(crestUrl(r.t)) + "' width='16' height='16' alt=''>" : "") + esc(r.t) + "</a>" +
        "<div class='sp-bar a'><i style='width:" + (r.xa / mx * 100).toFixed(1) + "%;background:#ff2a4d' data-tip='" + esc(r.sa + " set-piece shots against, " + (r.xa * r.n).toFixed(1) + " xG, " + r.ga + " goals conceded") + "'></i><b>" + r.xa.toFixed(2) + "</b></div>" +
        "<div class='sp-bar f'><i style='width:" + (r.xf / mx * 100).toFixed(1) + "%;background:#d7ff3a' data-tip='" + esc(r.sf + " set-piece shots, " + (r.xf * r.n).toFixed(1) + " xG, " + r.gf + " goals · penalties " + r.pen[1] + "/" + r.pen[0]) + "'></i><b>" + r.xf.toFixed(2) + "</b></div>" +
        "<span class='sp-g'>" + r.gf + " – " + r.ga + " <em style='color:" + (d >= 0 ? "#d7ff3a" : "#ff2a4d") + "'>" + (d >= 0 ? "+" : "") + d.toFixed(2) + "</em></span>" +
        "<span class='sp-sh' data-tip='" + esc("share of the club's non-penalty xG that came from set pieces") + "'>" + Math.round(r.share) + "%</span></div>";
    }).join("");
    document.getElementById("cmpSet").innerHTML = "<div class='cmp-controls'>" + seg + "</div>" + head + rows +
      "<p class='tp-note'>" + bi("Set pieces = shots from corners, free kicks and other set plays (penalties left out; they are in the tooltip). Goals: scored – conceded, then the xG difference per game. Share = part of the club's non-penalty xG.",
        "מצבים נייחים = בעיטות מקרנות, בעיטות חופשיות ומצבים נייחים אחרים (בלי פנדלים; הם מופיעים בטיפ). שערים: הבקיעה – ספגה, ואחריהם הפרש ה־xG למשחק. נתח = החלק מה־xG בלי פנדלים של הקבוצה.") + "</p>";
    document.querySelectorAll("#spSort .seg-btn").forEach(function (b) { b.addEventListener("click", function () { spSort = b.getAttribute("data-s"); renderSetPieces(); }); });
  }

  /* ---------- 14 · home v away (from the season's played matches) ---------- */
  function renderHomeAway() {
    var T = {};
    (D.matches || []).forEach(function (m) {
      if (!m.played || m.hs == null) return;
      [[m.home, m.hs, m.as, m.xg_home, m.xg_away, "h"], [m.away, m.as, m.hs, m.xg_away, m.xg_home, "a"]].forEach(function (q) {
        var r = (T[q[0]] = T[q[0]] || { h: { n: 0, pts: 0, gf: 0, ga: 0, xf: 0, xa: 0, w: 0, d: 0, l: 0 }, a: { n: 0, pts: 0, gf: 0, ga: 0, xf: 0, xa: 0, w: 0, d: 0, l: 0 } })[q[5]];
        r.n++; r.gf += q[1]; r.ga += q[2]; r.xf += q[3] || 0; r.xa += q[4] || 0;
        if (q[1] > q[2]) { r.w++; r.pts += 3; } else if (q[1] === q[2]) { r.d++; r.pts += 1; } else r.l++;
      });
    });
    var list = Object.keys(T).filter(function (t) { return T[t].h.n && T[t].a.n; }).map(function (t) {
      var r = T[t]; return { t: t, h: r.h, a: r.a, ph: r.h.pts / r.h.n, pa: r.a.pts / r.a.n };
    }).sort(function (x, y) { return (y.ph - y.pa) - (x.ph - x.pa); });
    if (!list.length) { document.getElementById("cmpHome").innerHTML = "<div class='empty'>" + bi("No matches played yet", "עדיין לא שוחקו משחקים") + "</div>"; return; }
    var W = 980, rh = 24, pl = 190, pr = 150, pt = 26, H = pt + list.length * rh + 10;
    function X(v) { return pl + v / 3 * (W - pl - pr); }
    var g = "";
    [0, 1, 2, 3].forEach(function (t) { g += "<line x1='" + X(t) + "' x2='" + X(t) + "' y1='" + (pt - 6) + "' y2='" + (H - 6) + "' class='cmp-grid'/><text x='" + X(t) + "' y='" + (pt - 10) + "' class='cmp-lab mid'>" + t + "</text>"; });
    list.forEach(function (r, i) {
      var y = pt + i * rh + rh / 2, d = r.ph - r.pa;
      function line(o, tag) { return tag + " " + o.w + "-" + o.d + "-" + o.l + ", " + (o.pts / o.n).toFixed(2) + " pts/game, goals " + o.gf + "-" + o.ga + ", xG " + (o.xf / o.n).toFixed(2) + "-" + (o.xa / o.n).toFixed(2) + " per game"; }
      var tip = r.t + " · " + line(r.h, "home") + " · " + line(r.a, "away");
      g += "<g data-tip='" + esc(tip) + "'><rect x='0' y='" + (y - rh / 2) + "' width='" + W + "' height='" + rh + "' class='ha-hit'/>" +
        (crestUrl(r.t) ? "<image href='" + esc(crestUrl(r.t)) + "' x='8' y='" + (y - 8) + "' width='16' height='16'/>" : "") +
        "<a href='" + teamUrl(r.t) + "'><text x='30' y='" + (y + 4) + "' class='ha-team'>" + esc(r.t) + "</text></a>" +
        "<line x1='" + X(r.pa) + "' x2='" + X(r.ph) + "' y1='" + y + "' y2='" + y + "' class='ha-link'/>" +
        "<circle cx='" + X(r.pa) + "' cy='" + y + "' r='6' fill='#9fd0ff'/><circle cx='" + X(r.ph) + "' cy='" + y + "' r='6' fill='#d7ff3a'/>" +
        "<text x='" + (W - pr + 14) + "' y='" + (y + 4) + "' class='cmp-lab'>" + r.ph.toFixed(2) + " / " + r.pa.toFixed(2) + "</text>" +
        "<text x='" + (W - 8) + "' y='" + (y + 4) + "' class='cmp-lab end' style='fill:" + (d >= 0 ? "var(--accent)" : "#ff2a4d") + "'>" + (d >= 0 ? "+" : "") + d.toFixed(2) + "</text></g>";
    });
    document.getElementById("cmpHome").innerHTML = "<svg viewBox='0 0 " + W + " " + H + "' class='cmp-svg'>" + g + "</svg>" +
      "<div class='tp-legend'><span><i style='background:#d7ff3a'></i>" + bi("points per game at home", "נקודות למשחק בבית") + "</span><span><i style='background:#9fd0ff'></i>" + bi("points per game away", "נקודות למשחק בחוץ") + "</span></div>" +
      "<p class='tp-note'>" + bi("Ordered by the gap between home and away. Hover a club for its record, goals and xG on each side.", "מסודר לפי הפער בין בית לחוץ. ריחוף מעל קבוצה מציג מאזן, שערים ו־xG בכל צד.") + "</p>";
  }

  /* ---------- wiring ---------- */
  function renderAll() {
    D = window.LL_DATA.seasons[season]; TP = window.LL_TEAMPAGE[season];
    if (!D || !TP) { document.getElementById("cmpGrid").innerHTML = "<div class='empty'><b>Missing data for " + esc(season) + "</b></div>"; return; }
    var keys = avail();
    if (keys.indexOf(stripKey) < 0) stripKey = "xg";
    fillSelect(document.getElementById("stripSel"), keys, stripKey);
    fillSelect(document.getElementById("mapX"), keys, mapX);
    fillSelect(document.getElementById("mapY"), keys, mapY);
    document.getElementById("mapPresets").innerHTML = PRESETS.filter(function (p) { return keys.indexOf(p.x) >= 0 && keys.indexOf(p.y) >= 0; })
      .map(function (p) { return "<button class='seg-btn' data-p='" + p.id + "' data-he='" + esc(p.he) + "'>" + esc(p.en) + "</button>"; }).join("");
    document.querySelectorAll("#mapPresets .seg-btn").forEach(function (b) {
      b.addEventListener("click", function () {
        var P = PRESETS.filter(function (p) { return p.id === b.getAttribute("data-p"); })[0];
        preset = P.id; mapX = P.x; mapY = P.y;
        document.getElementById("mapX").value = mapX; document.getElementById("mapY").value = mapY;
        renderMap();
      });
    });
    renderGrid(); renderStrip(); renderMap(); renderRace(); renderVs(); renderWins(); renderNets(); renderForm();
    renderState(); renderLosses(); renderSonar(); renderDepend(); renderSetPieces(); renderHomeAway();
    document.getElementById("cmpBack").href = "index.html#" + encodeURIComponent(season) + "/teams";
    document.getElementById("cmpPlayers").href = "player_compare.html#" + encodeURIComponent(season);
    history.replaceState(null, "", "#" + season);
    document.getElementById("footNote").textContent = "Club comparison · season " + season + " · generated " + (IDX.generated || "");
  }
  function start() {
    var h = location.hash.replace(/^#/, "");
    season = IDX.seasons[h] ? h : IDX.defaultSeason;
    var ss = document.getElementById("seasonSel");
    ss.innerHTML = Object.keys(IDX.seasons).sort().map(function (s) { return '<option value="' + s + '"' + (s === season ? " selected" : "") + ">" + s.replace("-", "/") + "</option>"; }).join("");
    ss.addEventListener("change", function () { season = ss.value; loadSeason(season, renderAll); });
    document.getElementById("stripSel").addEventListener("change", function (e) { stripKey = e.target.value; renderStrip(); });
    document.getElementById("vsA").addEventListener("change", function (e) { vsA = e.target.value; renderVs(); });
    document.getElementById("vsB").addEventListener("change", function (e) { vsB = e.target.value; renderVs(); });
    document.querySelectorAll("#lossMode .seg-btn").forEach(function (b) {
      b.addEventListener("click", function () {
        lossMode = b.getAttribute("data-m");
        document.querySelectorAll("#lossMode .seg-btn").forEach(function (x) { x.classList.toggle("active", x === b); });
        renderLosses();
      });
    });
    document.querySelectorAll("#winMode .seg-btn").forEach(function (b) {
      b.addEventListener("click", function () {
        winMode = b.getAttribute("data-m");
        document.querySelectorAll("#winMode .seg-btn").forEach(function (x) { x.classList.toggle("active", x === b); });
        renderWins();
      });
    });
    document.getElementById("mapX").addEventListener("change", function (e) { mapX = e.target.value; preset = null; renderMap(); });
    document.getElementById("mapY").addEventListener("change", function (e) { mapY = e.target.value; preset = null; renderMap(); });
    document.addEventListener("pointermove", function (e) {
      var t = e.target && e.target.closest && e.target.closest("[data-tip]");
      if (t) { tooltip.textContent = t.getAttribute("data-tip"); tooltip.style.opacity = "1"; tooltip.style.left = (e.clientX + 14) + "px"; tooltip.style.top = (e.clientY + 14) + "px"; }
      else tooltip.style.opacity = "0";
    });
    // labels drawn in JS (axis names, select options) follow the language toggle
    new MutationObserver(function () { if (D && TP) renderAll(); })
      .observe(document.documentElement, { attributes: true, attributeFilter: ["data-site-lang"] });
    loadSeason(season, renderAll);
  }
  start();
})();
