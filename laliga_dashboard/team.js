/* Team page. Reads data/<season>.js (standings, matches with goal timelines, crests)
   and team_pages/<season>.js (build_team_pages.py: formations, probable XI, goal locations,
   flanks, ranked metrics). URL: team.html#<season>/<Team>. Hebrew via data-he / data-he-html. */
(function () {
  "use strict";
  var IDX = window.LL_INDEX;
  window.LL_DATA = window.LL_DATA || { seasons: {} };
  window.LL_TEAMPAGE = window.LL_TEAMPAGE || {};
  var ACC = "#d7ff3a", RED = "#ff2a4d", BLUE = "#9fd0ff", MUTED = "#b9bfc9";
  var season, team, D, TP;
  var tooltip = document.getElementById("tooltip");

  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function profUrl(name) { return "player_compare.html#" + season + "/" + encodeURIComponent(team + " @@ " + name); }
  function f1(x) { return (Math.round(x * 10) / 10).toFixed(1); }
  function f2(x) { return (Math.round(x * 100) / 100).toFixed(2); }
  function bi(en, he, tag) { tag = tag || "span"; return "<" + tag + ' data-he="' + esc(he) + '">' + esc(en) + "</" + tag + ">"; }
  function biHtml(en, he, tag) { tag = tag || "span"; return "<" + tag + ' data-he-html="' + esc(he) + '">' + en + "</" + tag + ">"; }
  function crest(t, size) {
    var u = D && D.crests && D.crests[t];
    return u ? '<img class="crest" src="' + esc(u) + '" alt="" width="' + (size || 22) + '" height="' + (size || 22) + '">' : "";
  }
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
  function readHash() {
    var p = location.hash.replace(/^#/, "").split("/");
    var t = ""; try { t = decodeURIComponent(p[1] || ""); } catch (e) {}
    return { season: p[0] || "", team: t };
  }
  function writeHash() { history.replaceState(null, "", "#" + season + "/" + encodeURIComponent(team)); }

  /* ---------- metric catalogue: label + sentence in both languages ---------- */
  var M = {
    xg:     { en: "Chance creation", he: "יצירת מצבים", s: "creates {v} xG per game", sh: "מייצרת {v} xG למשחק", f: f2 },
    xga:    { en: "Chances allowed", he: "מצבים ליריבה", s: "allows {v} xG per game", sh: "מאפשרת {v} xG למשחק", f: f2 },
    gf:     { en: "Goals scored", he: "שערי זכות", s: "scores {v} goals per game", sh: "כובשת {v} שערים למשחק", f: f2 },
    ga:     { en: "Goals conceded", he: "שערי חובה", s: "concedes {v} goals per game", sh: "סופגת {v} שערים למשחק", f: f2 },
    finish: { en: "Finishing vs xG", he: "גימור מול xG", s: "scores {v} per game more than its chances are worth", sh: "כובשת {v} למשחק יותר משווי המצבים שלה", f: f2, signed: true },
    keep:   { en: "Defending vs xG", he: "הגנה מול xG", s: "concedes {v} per game fewer than the chances it allows", sh: "סופגת {v} למשחק פחות משווי המצבים שהיא מאפשרת", f: f2, signed: true },
    shots:  { en: "Shots", he: "בעיטות", s: "takes {v} shots per game", sh: "בועטת {v} פעמים למשחק", f: f1 },
    shotsA: { en: "Shots allowed", he: "בעיטות ליריבה", s: "allows {v} shots per game", sh: "מאפשרת {v} בעיטות למשחק", f: f1 },
    bigA:   { en: "Big chances allowed", he: "הזדמנויות גדולות ליריבה", s: "allows {v} big chances per game", sh: "מאפשרת {v} הזדמנויות גדולות למשחק", f: f2 },
    setGA:  { en: "Set-piece defending", he: "הגנה במצבים נייחים", s: "concedes {v} set-piece goals per game", sh: "סופגת {v} שערים ממצבים נייחים למשחק", f: f2 },
    headGA: { en: "Aerial defending", he: "הגנה באוויר", s: "concedes {v} headed goals per game", sh: "סופגת {v} שערי ראש למשחק", f: f2 },
    lateGA: { en: "Late-game defending", he: "הגנה בסיום המשחק", s: "concedes {v} goals per game after the 75th minute", sh: "סופגת {v} שערים למשחק אחרי הדקה ה־75", f: f2 },
    setGF:  { en: "Set-piece threat", he: "איום ממצבים נייחים", s: "scores {v} set-piece goals per game", sh: "כובשת {v} שערים ממצבים נייחים למשחק", f: f2 },
    fastGF: { en: "Counter-attacks", he: "מתפרצות", s: "scores {v} counter-attack goals per game", sh: "כובשת {v} שערים ממתפרצות למשחק", f: f2 },
    headGF: { en: "Aerial threat", he: "איום באוויר", s: "scores {v} headed goals per game", sh: "כובשת {v} שערי ראש למשחק", f: f2 },
    box:    { en: "Box entries", he: "כניסות לרחבה", s: "gets into the box {v} times per game", sh: "נכנסת לרחבה {v} פעמים למשחק", f: f1 },
    boxA:   { en: "Box entries allowed", he: "כניסות לרחבה ליריבה", s: "lets opponents into its box {v} times per game", sh: "מאפשרת ליריבות להיכנס לרחבה {v} פעמים למשחק", f: f1 },
    ppda:   { en: "Pressing (PPDA)", he: "לחץ (PPDA)", s: "lets opponents make {v} passes per defensive action", sh: "מאפשרת ליריבה {v} מסירות לכל פעולה הגנתית", f: f1 },
    cross:  { en: "Crossing", he: "הגבהות", s: "completes {v} crosses per game", sh: "משלימה {v} הגבהות למשחק", f: f1 },
    crossA: { en: "Crosses allowed", he: "הגבהות ליריבה", s: "allows {v} completed crosses per game", sh: "מאפשרת {v} הגבהות מוצלחות למשחק", f: f1 }
  };
  function metricText(k, v, lang) {
    var m = M[k], val = (m.signed && v > 0 ? "+" : "") + m.f(v);
    return (lang === "he" ? m.sh : m.s).replace("{v}", val);
  }

  /* ---------- hero ---------- */
  function renderHero() {
    var row = (D.standings || []).filter(function (r) { return r.team === team; })[0] || {};
    var T = TP.teams[team], mt = T.metrics || {};
    var form = (row.form || []).map(function (r) { return '<i class="tp-form ' + (r === "W" ? "w" : r === "L" ? "l" : "d") + '">' + r + "</i>"; }).join("");
    var kpi = function (v, en, he) { return '<div class="tp-kpi"><b>' + v + "</b>" + bi(en, he) + "</div>"; };
    document.getElementById("tpHero").innerHTML =
      '<div class="tp-id">' + crest(team, 64) + "<div><h2>" + esc(team) + "</h2>" +
      '<div class="tp-sub">' + bi("Season", "עונה") + " " + esc(season.replace("-", "/")) + " · " +
      (T.formations[0] ? bi("Usual shape", "מערך קבוע") + " <b>" + esc(T.formations[0][0]) + "</b>" : "") + "</div>" +
      '<div class="tp-formrow">' + form + "</div></div></div>" +
      '<div class="tp-kpis">' +
      kpi("#" + (row.rank || "–"), "Position", "מקום") +
      kpi(row.Pts != null ? row.Pts : "–", "Points", "נקודות") +
      kpi((row.W || 0) + "-" + (row.D || 0) + "-" + (row.L || 0), "W-D-L", "נ-ת-ה") +
      kpi((row.GF || 0) + ":" + (row.GA || 0), "Goals", "שערים") +
      kpi(mt.xg ? f2(mt.xg[0]) : "–", "xG / game", "xG למשחק") +
      kpi(mt.xga ? f2(mt.xga[0]) : "–", "xGA / game", "xGA למשחק") +
      "</div>";
  }

  /* ---------- scouting report ---------- */
  function renderReport() {
    var T = TP.teams[team], mt = T.metrics || {}, n = TP.n || 20, L = TP.league || {};
    var keys = Object.keys(M).filter(function (k) { return mt[k]; });
    var strong = keys.filter(function (k) { return mt[k][1] <= 3; }).sort(function (a, b) { return mt[a][1] - mt[b][1]; }).slice(0, 5);
    var weak = keys.filter(function (k) { return mt[k][1] >= n - 2; }).sort(function (a, b) { return mt[b][1] - mt[a][1]; }).slice(0, 5);
    function item(k, good) {
      var v = mt[k][0], r = mt[k][1];
      return '<li class="' + (good ? "pos" : "neg") + '"><span class="tp-rank">' + (good ? "#" + r : "#" + r) + "</span><div><b>" + bi(M[k].en, M[k].he) + "</b>" +
        '<span class="tp-sent" data-he="' + esc(metricText(k, v, "he") + " (ממוצע הליגה " + M[k].f(L[k]) + ")") + '">' +
        esc(metricText(k, v, "en") + " (league avg " + M[k].f(L[k]) + ")") + "</span></div></li>";
    }
    var none = function (en, he) { return '<li class="none">' + bi(en, he) + "</li>"; };
    var cols = '<div class="tp-sw"><h3 class="pos">' + bi("Strengths", "חוזקות") + "</h3><ul>" +
      (strong.length ? strong.map(function (k) { return item(k, true); }).join("") : none("No metric in the league's top 3.", "אין מדד בין 3 הטובים בליגה.")) +
      '</ul></div><div class="tp-sw"><h3 class="neg">' + bi("Weaknesses", "חולשות") + "</h3><ul>" +
      (weak.length ? weak.map(function (k) { return item(k, false); }).join("") : none("No metric in the league's bottom 3.", "אין מדד בין 3 החלשים בליגה.")) + "</ul></div>";
    // full ranking strip: every metric, rank 1 (left) .. 20 (right)
    var strip = keys.sort(function (a, b) { return mt[a][1] - mt[b][1]; }).map(function (k) {
      var r = mt[k][1], pct = (r - 1) / Math.max(1, n - 1) * 100, cls = r <= 3 ? "pos" : r >= n - 2 ? "neg" : "";
      return '<div class="tp-rk"><span class="tp-rk-l">' + bi(M[k].en, M[k].he) + '</span><span class="tp-rk-v">' + (M[k].signed && mt[k][0] > 0 ? "+" : "") + M[k].f(mt[k][0]) +
        '</span><div class="tp-rk-track"><i class="' + cls + '" style="left:' + pct.toFixed(1) + '%"></i></div><span class="tp-rk-n">#' + r + "</span></div>";
    }).join("");
    document.getElementById("tpReport").innerHTML = '<div class="tp-sw-wrap">' + cols + "</div>" +
      '<details class="tp-all"><summary>' + bi("Every metric, ranked (1 = best in the league)", "כל המדדים, מדורגים (1 = הטוב בליגה)") + '</summary><div class="tp-rks">' + strip + "</div></details>";
  }

  /* ---------- probable XI on a vertical pitch ---------- */
  var LINE_Y = { GK: 9, D: 25, DM: 40, M: 53, AM: 68, F: 84 };
  function lineOf(code) {
    if (code === "GK") return "GK";
    if (/^D[RCL]$/.test(code)) return "D";
    if (code === "DMC") return "DM";
    if (/^(M[RCL]|DM[RL])$/.test(code)) return "M";
    if (/^AM/.test(code)) return "AM";
    return "F";
  }
  function sideRank(code) { return /L$/.test(code) ? 0 : /R$/.test(code) ? 2 : 1; }
  function pitchSvg(W, H, inner, half) {
    var s = '<svg viewBox="0 0 ' + W + " " + H + '" class="tp-pitch" role="img">' +
      '<rect x="0" y="0" width="' + W + '" height="' + H + '" class="tp-turf"/>';
    if (!half) {
      s += '<rect x="2" y="2" width="' + (W - 4) + '" height="' + (H - 4) + '" class="tp-ln"/>' +
        '<line x1="2" y1="' + H / 2 + '" x2="' + (W - 2) + '" y2="' + H / 2 + '" class="tp-ln"/>' +
        '<circle cx="' + W / 2 + '" cy="' + H / 2 + '" r="9" class="tp-ln"/>' +
        '<rect x="' + (W / 2 - 20) + '" y="2" width="40" height="16" class="tp-ln"/>' +
        '<rect x="' + (W / 2 - 20) + '" y="' + (H - 18) + '" width="40" height="16" class="tp-ln"/>';
    }
    return s + inner + "</svg>";
  }
  function renderXI() {
    var T = TP.teams[team], xi = T.xi || [];
    if (!xi.length) { document.getElementById("tpXI").innerHTML = '<div class="empty"><b>' + bi("No line-ups yet", "עדיין אין הרכבים") + "</b></div>"; return; }
    var W = 68, H = 105, lines = {};
    function role(p) { return p.role || p.pos; }
    xi.forEach(function (p) { (lines[lineOf(role(p))] = lines[lineOf(role(p))] || []).push(p); });
    var hasDM = !!lines.DM, g = "";
    Object.keys(lines).forEach(function (ln) {
      var arr = lines[ln];
      var yy = LINE_Y[ln] + (ln === "M" && !hasDM ? -5 : 0);
      // across: the player's real average width (y 100 = the club's left = screen left),
      // falling back to the code's side; then pushed apart so names never collide
      var xs = arr.map(function (p) {
        return p.ap ? 7 + (W - 14) * (100 - p.ap[1]) / 100 : W / 2 + (sideRank(role(p)) - 1) * 22;
      });
      var order = arr.map(function (_, i) { return i; }).sort(function (a, b) { return xs[a] - xs[b]; });
      var gap = arr.length >= 5 ? 13 : arr.length === 4 ? 15 : 18;
      for (var k = 1; k < order.length; k++) xs[order[k]] = Math.max(xs[order[k]], xs[order[k - 1]] + gap);
      var over = xs[order[order.length - 1]] - (W - 7);
      if (over > 0) order.forEach(function (i) { xs[i] -= over; });
      for (k = order.length - 2; k >= 0; k--) xs[order[k]] = Math.min(xs[order[k]], xs[order[k + 1]] - gap);
      var under = 7 - xs[order[0]];
      if (under > 0) order.forEach(function (i) { xs[i] += under; });
      // the back line also shows depth: a full-back who lives in midfield sits higher
      var dmean = 0, nd = 0;
      if (ln === "D") arr.forEach(function (p) { if (p.ap) { dmean += p.ap[0]; nd++; } });
      dmean = nd ? dmean / nd : 0;
      arr.forEach(function (p, i) {
        var x = xs[i], lift = ln === "D" && p.ap && nd ? Math.max(-4, Math.min(8, (p.ap[0] - dmean) * 0.8)) : 0;
        var y = H - (yy + lift) * H / 100;
        var parts = p.name.split(" "), last = parts[parts.length - 1];
        // "Vinicius Junior" / "Ze Neto": the suffix is not the name people use
        if (parts.length > 1 && /^(junior|jr\.?|filho|neto|sobrinho)$/i.test(last)) last = parts[0];
        var info = esc(p.name) + " · " + esc(role(p)) + (role(p) !== p.pos ? " (WhoScored: " + esc(p.pos) + ")" : "") +
          " · " + p.slot + "/" + T.formations[0][1] + (p.ap ? " · avg position " + p.ap[0] + " / " + p.ap[1] : "");
        g += '<a href="' + esc(profUrl(p.name)) + '"><g class="tp-pl' + (role(p) !== p.pos ? " moved" : "") + '" data-tip="' + info + '"><circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="4.2"/>' +
          '<text x="' + x.toFixed(1) + '" y="' + (y + 1.3).toFixed(1) + '" class="tp-pos">' + esc(role(p)) + "</text>" +
          '<text x="' + x.toFixed(1) + '" y="' + (y + 8.6).toFixed(1) + '" class="tp-name">' + esc(last) + "</text></g></a>";
      });
    });
    g += '<text x="4" y="8" class="tp-shape">' + esc(T.formations[0][0]) + "</text>";
    document.getElementById("tpXI").innerHTML = pitchSvg(W, H, g);
    var total = T.formations.reduce(function (a, f) { return a + f[1]; }, 0);
    document.getElementById("tpShapes").innerHTML = '<div class="tp-shapes-h">' + bi("Shapes used", "מערכים ששימשו") + "</div>" +
      T.formations.map(function (f) {
        return '<div class="tp-shape-row"><b>' + esc(f[0]) + '</b><div class="tp-bar"><i style="width:' + (f[1] / total * 100).toFixed(1) + '%"></i></div><span>' + f[1] + "</span></div>";
      }).join("");
    document.getElementById("tpStarters").innerHTML = "<table class='rank'><thead><tr><th>#</th><th class='team'>" + bi("Player", "שחקן") +
      "</th><th>" + bi("Pos", "עמדה") + "</th><th>" + bi("Starts", "פתיחות") + "</th><th>" + bi("Mins", "דקות") + "</th><th>" + bi("G", "ש") + "</th><th>" + bi("A", "ב") + "</th></tr></thead><tbody>" +
      T.starters.map(function (p, i) {
        var inXI = xi.some(function (q) { return q.name === p.name; });
        return "<tr" + (inXI ? " class='tp-inxi'" : "") + "><td class='pos'>" + (i + 1) + "</td><td class='team'><a class='plink' href='" + esc(profUrl(p.name)) + "'>" + esc(p.name) + "</a></td><td" + (p.role && p.role !== p.pos ? " class='tp-moved' title='WhoScored: " + esc(p.pos) + "'" : "") + ">" + esc(p.role || p.pos) +
          "</td><td class='pts'>" + p.starts + "</td><td>" + p.mins + "</td><td>" + p.g + "</td><td>" + p.a + "</td></tr>";
      }).join("") + "</tbody></table>";
  }

  /* ---------- goal maps (shooter's frame: x 50..100 toward goal, y 100 = shooter's left) ---------- */
  var SIT = { open: ["Open play", "משחק פתוח", ACC], fast: ["Counter-attack", "מתפרצת", BLUE], set: ["Set piece", "מצב נייח", "#ffb020"], pen: ["Penalty", "פנדל", RED] };
  var ZONE = { six: ["Six-yard box", "רחבת 5"], boxC: ["Box · central", "רחבה · מרכז"], boxW: ["Box · wide", "רחבה · צדדים"], out: ["Outside the box", "מחוץ לרחבה"] };
  function goalMap(hostId, goals, shots, conceded) {
    var W = 68, H = 52.5;
    function X(y) { return (100 - y) / 100 * W; }
    function Y(x) { return (100 - x) / 50 * H; }
    var g = '<rect x="1" y="0" width="' + (W - 2) + '" height="' + (H - 1) + '" class="tp-ln"/>' +
      '<rect x="' + X(78.9) + '" y="0" width="' + (X(21.1) - X(78.9)) + '" height="' + Y(83) + '" class="tp-ln"/>' +
      '<rect x="' + X(63.2) + '" y="0" width="' + (X(36.8) - X(63.2)) + '" height="' + Y(94.2) + '" class="tp-ln"/>' +
      '<rect x="' + (W / 2 - 3.7) + '" y="-1.2" width="7.4" height="1.6" class="tp-goal"/>';
    (shots || []).forEach(function (s) {
      if (s[3]) return;
      g += '<circle cx="' + X(s[1]).toFixed(1) + '" cy="' + Y(s[0]).toFixed(1) + '" r="' + (0.5 + Math.sqrt(s[2]) * 2.2).toFixed(2) + '" class="tp-shot"/>';
    });
    goals.forEach(function (r) {
      var c = SIT[r[4]] || SIT.open;
      g += '<circle cx="' + X(r[1]).toFixed(1) + '" cy="' + Y(r[0]).toFixed(1) + '" r="1.6" fill="' + c[2] + '" class="tp-gdot" data-tip="' +
        esc((r[3] || "?") + " · " + r[2] + "′ · " + c[0] + (r[5] ? " · header" : "")) + '"/>';
    });
    // flank labels in the defending (conceded) or attacking (scored) club's own frame
    var lft = conceded ? ["their right", "הימין שלה"] : ["their left", "השמאל שלה"], rgt = conceded ? ["their left", "השמאל שלה"] : ["their right", "הימין שלה"];
    var who = conceded ? ["Own goal", "השער שלה"] : ["Opponent goal", "שער היריבה"];
    g += '<text x="2.5" y="' + (H - 3) + '" class="tp-mlab" data-he="' + lft[1] + '">' + lft[0] + "</text>" +
      '<text x="' + (W - 2.5) + '" y="' + (H - 3) + '" class="tp-mlab end" data-he="' + rgt[1] + '">' + rgt[0] + "</text>" +
      '<text x="' + W / 2 + '" y="' + (H - 3) + '" class="tp-mlab mid" data-he="' + who[1] + ' ↑">' + who[0] + " ↑</text>";
    document.getElementById(hostId).innerHTML = '<svg viewBox="0 -2 ' + W + " " + (H + 2) + '" class="tp-pitch half" role="img"><rect x="0" y="-2" width="' + W + '" height="' + (H + 2) + '" class="tp-turf"/>' + g + "</svg>" +
      '<div class="tp-legend">' + Object.keys(SIT).map(function (k) { return '<span><i style="background:' + SIT[k][2] + '"></i>' + bi(SIT[k][0], SIT[k][1]) + "</span>"; }).join("") +
      (shots ? '<span><i class="ring"></i>' + bi("Shot, no goal (size = xG)", "בעיטה בלי שער (גודל = xG)") + "</span>" : "") + "</div>";
  }
  function sumBlock(hostId, sum, total, leagueSum, conceded) {
    function bars(obj, defs, lg) {
      return Object.keys(defs).map(function (k) {
        var v = obj[k] || 0, pct = total ? v / total * 100 : 0, lp = lg ? lg[k] : null;
        return '<div class="tp-zrow"><span class="tp-zl">' + bi(defs[k][0], defs[k][1]) + '</span><div class="tp-bar ' + (conceded ? "neg" : "") + '"><i style="width:' + pct.toFixed(1) + '%"></i>' +
          (lp != null ? '<em style="left:' + lp.toFixed(1) + '%"></em>' : "") + '</div><span class="tp-zv">' + v + " · " + Math.round(pct) + "%</span></div>";
      }).join("");
    }
    var sitDefs = {}; Object.keys(SIT).forEach(function (k) { sitDefs[k] = SIT[k]; });
    var html = '<div class="tp-sum-total"><b>' + total + "</b> " + (conceded ? bi("goals conceded", "שערים שנספגו") : bi("goals scored", "שערים שנכבשו")) +
      " · <b>" + (sum.head || 0) + "</b> " + bi("headers", "בראש") + "</div>" +
      '<h4 class="tp-h4">' + bi("By zone", "לפי אזור") + "</h4>" + bars(sum.zone || {}, ZONE, leagueSum.zone) +
      '<h4 class="tp-h4">' + bi("By situation", "לפי מצב") + "</h4>" + bars(sum.sit || {}, sitDefs, leagueSum.sit) +
      '<p class="tp-note">' + bi("Thin mark = league-wide share.", "הקו הדק = החלק בכל הליגה.") + "</p>";
    document.getElementById(hostId).innerHTML = html;
  }
  function leagueShares(key) {
    var z = {}, s = {}, tz = 0;
    Object.keys(TP.teams).forEach(function (t) {
      var x = TP.teams[t][key];
      Object.keys(x.zone || {}).forEach(function (k) { z[k] = (z[k] || 0) + x.zone[k]; tz += x.zone[k]; });
      Object.keys(x.sit || {}).forEach(function (k) { s[k] = (s[k] || 0) + x.sit[k]; });
    });
    Object.keys(z).forEach(function (k) { z[k] = z[k] / tz * 100; });
    Object.keys(s).forEach(function (k) { s[k] = s[k] / tz * 100; });
    return { zone: z, sit: s };
  }

  /* ---------- flanks ---------- */
  function renderFlanks() {
    var T = TP.teams[team];
    function share(o) { var t = (o.L || 0) + (o.C || 0) + (o.R || 0) || 1; return { L: (o.L || 0) / t * 100, C: (o.C || 0) / t * 100, R: (o.R || 0) / t * 100, n: t }; }
    function lg(kind) { var s = { L: 0, C: 0, R: 0 }; Object.keys(TP.teams).forEach(function (t) { var c = TP.teams[t].channels[kind]; s.L += c.L || 0; s.C += c.C || 0; s.R += c.R || 0; }); return share(s); }
    function block(kind, title, he, neg) {
      var me = share(T.channels[kind]), L = lg(kind), mp = T.mp || 1;
      var defs = [["L", "Left", "שמאל"], ["C", "Centre", "מרכז"], ["R", "Right", "ימין"]];
      var top = defs.slice().sort(function (a, b) { return (me[b[0]] - L[b[0]]) - (me[a[0]] - L[a[0]]); })[0];
      var diff = me[top[0]] - L[top[0]];
      var verdict = kind === "made"
        ? (diff > 3 ? ["Uses the " + top[1].toLowerCase() + " more than the league: " + Math.round(me[top[0]]) + "% of its entries (league " + Math.round(L[top[0]]) + "%).",
                      "משתמשת ב" + top[2] + " יותר מהליגה: " + Math.round(me[top[0]]) + "% מהכניסות שלה (ליגה " + Math.round(L[top[0]]) + "%)."]
                    : ["Balanced across the flanks.", "מאוזנת בין האגפים."])
        : (diff > 3 ? ["Most exposed on its " + top[1].toLowerCase() + ": " + Math.round(me[top[0]]) + "% of what it allows (league " + Math.round(L[top[0]]) + "%).",
                      "הכי חשופה ב" + top[2] + " שלה: " + Math.round(me[top[0]]) + "% ממה שהיא מאפשרת (ליגה " + Math.round(L[top[0]]) + "%)."]
                    : ["No flank stands out as a weak side.", "אין אגף שבולט כחלש."]);
      return '<div class="card tp-flank"><h3>' + bi(title, he) + '</h3><div class="tp-flank-n">' + f1(me.n / mp) + " " + bi("per game", "למשחק") + "</div>" +
        defs.map(function (d) {
          return '<div class="tp-zrow"><span class="tp-zl">' + bi(d[1], d[2]) + '</span><div class="tp-bar ' + (neg ? "neg" : "") + '"><i style="width:' + me[d[0]].toFixed(1) + '%"></i><em style="left:' + L[d[0]].toFixed(1) + '%"></em></div><span class="tp-zv">' + Math.round(me[d[0]]) + "%</span></div>";
        }).join("") + '<p class="tp-verdict" data-he="' + esc(verdict[1]) + '">' + esc(verdict[0]) + "</p></div>";
    }
    document.getElementById("tpFlanks").innerHTML = block("made", "Attack: final-third entries", "התקפה: כניסות לשליש האחרון", false) +
      block("allowed", "Defence: entries allowed", "הגנה: כניסות שהיא מאפשרת", true);
  }

  /* ---------- goal timing + game state (from the season bundle's goal timelines) ---------- */
  var BUCKETS = ["1-15", "16-30", "31-45", "46-60", "61-75", "76-90+"];
  function bucket(min) { return Math.max(0, Math.min(5, Math.floor((Math.max(1, min) - 1) / 15))); }
  function timingTable() {
    var T = {};
    (D.matches || []).forEach(function (m) {
      if (!m.played || !m.gt) return;
      [m.home, m.away].forEach(function (t) { var r = T[t] || (T[t] = { team: t, mp: 0, f: [0, 0, 0, 0, 0, 0], a: [0, 0, 0, 0, 0, 0] }); r.mp++; });
      m.gt.g.forEach(function (ev) {
        var b = bucket(ev[0]), sc = ev[1] === 0 ? m.home : m.away, cd = ev[1] === 0 ? m.away : m.home;
        T[sc].f[b]++; T[cd].a[b]++;
      });
    });
    return T;
  }
  function renderTiming() {
    var TT = timingTable(), me = TT[team];
    var host = document.getElementById("tpTiming");
    if (!me) { host.innerHTML = '<div class="empty"><b>' + bi("No goal timelines yet", "עדיין אין רצפי שערים") + "</b></div>"; return; }
    var teams = Object.keys(TT), lgF = [0, 0, 0, 0, 0, 0], lgMp = 0;
    teams.forEach(function (t) { TT[t].f.forEach(function (v, i) { lgF[i] += v; }); lgMp += TT[t].mp; });
    var avg = lgF.map(function (v) { return v / lgMp * me.mp; });   // league goals per club over the same number of games
    var max = Math.max.apply(null, me.f.concat(me.a, avg)) || 1;
    var H = 150, cols = BUCKETS.map(function (b, i) {
      var hf = me.f[i] / max * H, ha = me.a[i] / max * H, hl = avg[i] / max * H;
      return '<div class="tp-tcol"><div class="tp-tbars" style="height:' + H + 'px">' +
        '<div class="tp-tb f" style="height:' + hf.toFixed(1) + 'px" title="' + me.f[i] + '"><span>' + me.f[i] + "</span></div>" +
        '<div class="tp-tb a" style="height:' + ha.toFixed(1) + 'px" title="' + me.a[i] + '"><span>' + me.a[i] + "</span></div>" +
        '<em style="bottom:' + hl.toFixed(1) + 'px"></em></div><div class="tp-tlab">' + b + "′</div></div>";
    }).join("");
    var net = me.f.map(function (v, i) { return v - me.a[i]; });
    var bestI = net.indexOf(Math.max.apply(null, net)), worstI = net.indexOf(Math.min.apply(null, net));
    var verdict = '<p class="tp-verdict"><span data-he="' + esc("הרבע־שעה החזק: " + BUCKETS[bestI] + "′ (" + (net[bestI] >= 0 ? "+" : "") + net[bestI] + "). החלש: " + BUCKETS[worstI] + "′ (" + (net[worstI] >= 0 ? "+" : "") + net[worstI] + ").") + '">' +
      esc("Strongest quarter-hour: " + BUCKETS[bestI] + "′ (" + (net[bestI] >= 0 ? "+" : "") + net[bestI] + "). Weakest: " + BUCKETS[worstI] + "′ (" + (net[worstI] >= 0 ? "+" : "") + net[worstI] + ").") + "</span></p>";
    host.innerHTML = '<div class="tp-timing">' + cols + '</div><div class="tp-legend"><span><i style="background:' + ACC + '"></i>' + bi("Scored", "כבשה") +
      '</span><span><i style="background:' + RED + '"></i>' + bi("Conceded", "ספגה") + '</span><span><i class="dash"></i>' + bi("League average (goals scored)", "ממוצע הליגה (שערים שנכבשו)") + "</span></div>" + verdict;

    // game state: share of match time ahead / level / behind (same maths as the Team Lab table)
    var l = 0, d = 0, tr = 0, len = 0;
    (D.matches || []).forEach(function (m) {
      if (!m.played || !m.gt || !m.gt.len || (m.home !== team && m.away !== team)) return;
      var home = m.home === team, t = 0, diff = 0;
      m.gt.g.forEach(function (ev) {
        var dur = Math.max(0, ev[0] - t), my = home ? diff : -diff;
        if (my > 0) l += dur; else if (my < 0) tr += dur; else d += dur;
        diff += ev[1] === 0 ? 1 : -1; t = Math.max(t, ev[0]);
      });
      var rest = Math.max(0, m.gt.len - t), my2 = home ? diff : -diff;
      if (my2 > 0) l += rest; else if (my2 < 0) tr += rest; else d += rest;
      len += m.gt.len;
    });
    if (len) {
      var pl = l / len * 100, pd = d / len * 100, pt = tr / len * 100;
      document.getElementById("tpState").innerHTML = '<h4 class="tp-h4">' + bi("Match time ahead · level · behind", "זמן משחק ביתרון · בתיקו · בפיגור") + "</h4>" +
        '<div class="gs-bar tp-gs"><i class="gs-lead" style="width:' + pl.toFixed(2) + '%"></i><i class="gs-level" style="width:' + pd.toFixed(2) + '%"></i><i class="gs-trail" style="width:' + pt.toFixed(2) + '%"></i></div>' +
        '<div class="tp-gs-l"><span>' + bi("Ahead", "ביתרון") + " <b>" + Math.round(pl) + "%</b> · " + Math.round(l / me.mp) + "′</span><span>" + bi("Level", "בתיקו") + " <b>" + Math.round(pd) + "%</b> · " + Math.round(d / me.mp) +
        "′</span><span>" + bi("Behind", "בפיגור") + " <b>" + Math.round(pt) + "%</b> · " + Math.round(tr / me.mp) + "′</span></div>";
    }
  }

  /* ---------- wiring ---------- */
  function renderAll() {
    D = window.LL_DATA.seasons[season]; TP = window.LL_TEAMPAGE[season];
    if (!D || !TP) { document.getElementById("tpHero").innerHTML = '<div class="empty"><b>Missing data for ' + esc(season) + "</b><span>Run build_team_pages.py.</span></div>"; return; }
    var teams = Object.keys(TP.teams).sort();
    if (!TP.teams[team]) team = ((D.standings || [])[0] || {}).team || teams[0];
    var ts = document.getElementById("teamSel");
    ts.innerHTML = teams.map(function (t) { return "<option" + (t === team ? " selected" : "") + ">" + esc(t) + "</option>"; }).join("");
    writeHash();
    renderHero(); renderReport(); renderXI();
    var T = TP.teams[team];
    goalMap("tpConcededMap", T.conceded, T.shotsAgainst, true);
    sumBlock("tpConcededSum", T.concededSum, T.conceded.length, leagueShares("concededSum"), true);
    goalMap("tpScoredMap", T.scored, null, false);
    sumBlock("tpScoredSum", T.scoredSum, T.scored.length, leagueShares("scoredSum"), false);
    renderFlanks(); renderTiming();
    document.getElementById("tpBack").href = "index.html#" + encodeURIComponent(season) + "/teams";
    document.getElementById("tpCompare").href = "compare.html#" + encodeURIComponent(season);
    document.getElementById("footNote").textContent = "Team page · season " + season + " · " + T.mp + " matches with event data · generated " + (IDX.generated || "");
  }
  function start() {
    var h = readHash();
    season = IDX.seasons[h.season] ? h.season : IDX.defaultSeason;
    team = h.team;
    var ss = document.getElementById("seasonSel");
    ss.innerHTML = Object.keys(IDX.seasons).sort().map(function (s) { return '<option value="' + s + '"' + (s === season ? " selected" : "") + ">" + s.replace("-", "/") + "</option>"; }).join("");
    ss.addEventListener("change", function () { season = ss.value; loadSeason(season, renderAll); });
    document.getElementById("teamSel").addEventListener("change", function (e) { team = e.target.value; renderAll(); window.scrollTo({ top: 0 }); });
    document.addEventListener("pointermove", function (e) {
      var t = e.target && e.target.closest && e.target.closest("[data-tip]");
      if (t) { tooltip.textContent = t.getAttribute("data-tip"); tooltip.style.opacity = "1"; tooltip.style.left = (e.clientX + 14) + "px"; tooltip.style.top = (e.clientY + 14) + "px"; }
      else tooltip.style.opacity = "0";
    });
    // a pasted link / edited hash on the open page switches club and season too
    window.addEventListener("hashchange", function () {
      var h = readHash();
      if (h.season === season && h.team === team) return;
      if (IDX.seasons[h.season]) { season = h.season; ss.value = season; }
      team = h.team;
      loadSeason(season, function () { renderAll(); window.scrollTo({ top: 0 }); });
    });
    loadSeason(season, renderAll);
  }
  start();
})();
