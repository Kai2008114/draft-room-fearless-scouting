const $ = s => document.querySelector(s);
const api = (p, body) => fetch(p, body ? {method: "POST", body: JSON.stringify(body)} : {}).then(r => r.json());
const pct = (a, b) => b ? Math.round(a * 100 / b) + "%" : "-";
let TEAMS = [], CHAMPS = [], MODEL = null;
/* Original initials badge (no Riot art): two letters on a colour derived from the name. */
const bd = n => {
  const w = String(n).replace(/[^A-Za-z ]+/g, " ").trim().split(/\s+/).filter(Boolean);
  const t = (w.length > 1 ? w[0][0] + w[1][0] : (w[0] || "?").slice(0, 2)).toUpperCase();
  let h = 0; for (const c of String(n)) h = (h * 31 + c.charCodeAt(0)) % 360;
  return `<i class="bd" style="--h:${h}">${t}</i>`;
};

document.querySelectorAll("nav button").forEach(b => b.onclick = () => {
  document.querySelectorAll("nav button").forEach(x => x.classList.toggle("on", x === b));
  ["scout", "macro", "draft", "method"].forEach(t => $("#" + t).hidden = t !== b.dataset.t);
});

/* ---------- Scout ---------- */
async function loadScout() {
  const p = await api("/api/profile?team=" + encodeURIComponent($("#sTeam").value));
  const bar = (v, m) => `<div class="bar"><i style="width:${Math.min(100, v * 100 / m)}%"></i></div>`;
  const maxp = Math.max(...p.picks.map(x => x.pick_rate), .01);
  $("#sBody").innerHTML = `
  <div class="kpis">
    <div class="kpi"><b>${p.wins}-${p.games - p.wins}</b><span>game record (${pct(p.wins, p.games)}, n=${p.games})</span></div>
    <div class="kpi"><b>${p.blue.w}/${p.blue.n}</b><span>blue side wins (${pct(p.blue.w, p.blue.n)})</span></div>
    <div class="kpi"><b>${p.red.w}/${p.red.n}</b><span>red side wins (${pct(p.red.w, p.red.n)})</span></div>
    <div class="kpi"><b>${p.elo}</b><span>team rating (Elo, 1500 = avg)</span></div>
    <div class="kpi"><b>${p.last}</b><span>last game in data</span></div>
  </div>
  <div class="row"><div class="col" style="flex:1.2">
    <div class="card"><h3>Tendencies worth acting on</h3>
      ${p.insights.length ? p.insights.map(i => `<div class="insight">${i.text}<small>evidence: n=${i.n} games</small></div>`).join("") : '<span class="note">Not enough games for stable findings.</span>'}
    </div>
    <div class="card"><h3>Most-played champions &middot; by Fearless game number</h3>
      <table><tr><th>Champion</th><th>Pick rate</th><th></th><th class="n">Won/n</th><th class="n">G1</th><th class="n">G2</th><th class="n">G3+</th></tr>
      ${p.picks.map(x => `<tr><td>${bd(x.champ)}${x.champ}</td><td class="n">${Math.round(x.pick_rate * 100)}%</td><td>${bar(x.pick_rate, maxp)}</td>
        <td class="n">${x.wins}/${x.n}</td><td class="n">${x.g1}</td><td class="n">${x.g2}</td><td class="n">${x.g3p}</td></tr>`).join("")}</table>
      <div class="ev">G1/G2/G3+ = games where the pick appeared. Games per slot: G1 ${p.by_game[1] || 0}, G2 ${p.by_game[2] || 0}, G3+ ${p.by_game[3] || 0}.</div>
    </div></div>
  <div class="col">
    <div class="card"><h3>Player signatures</h3>
      ${p.players.map(pl => `<div style="margin-bottom:8px"><b>${pl.player}</b> <span class="ev">${pl.games} games</span><br>
        ${pl.top.map(t => `<span class="chip">${bd(t.champ)}${t.champ} ${t.w}/${t.n}</span>`).join("")}</div>`).join("")}</div>
    <div class="card"><h3>They ban</h3>${p.bans_by.map(b => `<span class="chip">${bd(b.champ)}${b.champ} ${b.n}</span>`).join("")}
      <div class="ev">chips show times banned across ${p.games} games</div></div>
    <div class="card"><h3>Banned against them</h3>${p.bans_against.map(b => `<span class="chip">${bd(b.champ)}${b.champ} ${b.n}</span>`).join("")}</div>
  </div></div>`;
}


/* ---------- Macro ---------- */
const mmss = t => Math.floor(t / 60) + ":" + String(Math.floor(t % 60)).padStart(2, "0");
let FM = {phase: "early", mode: "got"};
async function loadMacro() {
  const t = $("#mTeam").value, m = await api("/api/macro?team=" + encodeURIComponent(t));
  const L = m.length, o = m.objectives;
  const wr = (w, n) => n ? Math.round(w * 100 / n) + "%" : "-";
  const tl = o.filter(x => x.median_t).sort((a, b) => a.median_t - b.median_t);
  const maxT = Math.max(2100, ...tl.map(x => x.median_t)) + 60;
  $("#mBodyMacro").innerHTML = `
  <div class="kpis">
    <div class="kpi"><b>${L.median}</b><span>median game length (n=${L.n})</span></div>
    <div class="kpi"><b>${L.short_wr.w}/${L.short_wr.n}</b><span>wins in games under 30 min (${wr(L.short_wr.w, L.short_wr.n)})</span></div>
    <div class="kpi"><b>${L.long_wr.w}/${L.long_wr.n}</b><span>wins in games over 35 min (${wr(L.long_wr.w, L.long_wr.n)})</span></div>
    <div class="kpi"><b>${m.kill_diff10.mean > 0 ? "+" : ""}${m.kill_diff10.mean}</b><span>avg kill diff at 10:00 (ahead ${m.kill_diff10.ahead}, behind ${m.kill_diff10.behind})</span></div>
    <div class="kpi"><b>${m.plates14}</b><span>turret plates per game by 14:00</span></div>
  </div>
  <div class="row"><div class="col" style="flex:1.3">
    <div class="card"><h3>How to play against them (macro)</h3>
      ${m.playbook.length ? m.playbook.map(p => `<div class="insight">${p.text}<small>evidence: n=${p.n} games</small></div>`).join("") : '<span class="note">No objective stands out with enough games.</span>'}
      <div class="ev">Scuttle side (first crab): bot ${m.scuttle_side.bot || 0}, top ${m.scuttle_side.top || 0}. First tower lane: bot ${m.first_tower_lane.bot || 0}, mid ${m.first_tower_lane.mid || 0}, top ${m.first_tower_lane.top || 0}.</div>
    </div>
    <div class="card"><h3>Objective priority &middot; how often they get it, when, and what it is worth</h3>
      <table><tr><th>Objective</th><th class="n">Get it</th><th></th><th class="n">Median</th><th class="n">Win if got</th><th class="n">Win if not</th><th class="n">League if got</th></tr>
      ${o.map(x => `<tr><td>${x.label}</td><td class="n lift">${x.n_yes}/${x.N}</td><td><div class="bar"><i style="width:${x.rate * 100}%"></i></div></td>
        <td class="n">${x.median_txt || "-"}</td><td class="n lift">${x.w_yes}/${x.n_yes} ${wr(x.w_yes, x.n_yes)}</td><td class="n lift">${x.w_no}/${x.n_no} ${wr(x.w_no, x.n_no)}</td>
        <td class="n">${Math.round(x.league_wr * 100)}%</td></tr>`).join("")}</table>
      <div class="ev">Win-rates are correlations: leading teams take more objectives. Drake lead / Baron / Atakhan are shown for context but excluded from the playbook.</div>
    </div>
    <div class="card"><h3>Tempo ladder &middot; median time they take each objective</h3>
      <div>${tl.filter(x => x.group !== "kill" || true).map(x => `<div style="display:flex;align-items:center;gap:10px;margin:5px 0"><span style="width:150px;font-size:12.5px">${x.label}</span><div style="position:relative;flex:1;height:2px;background:var(--line)"><i style="position:absolute;left:${x.median_t / maxT * 100}%;top:-4px;width:10px;height:10px;border-radius:50%;background:var(--c9);transform:translateX(-50%)"></i></div><b class="lift" style="width:48px;text-align:right">${x.median_txt}</b></div>`).join("")}<div class="ev" style="margin-left:160px">axis: 0 to ${mmss(maxT)}</div></div></div></div>
  <div class="col">
    <div class="card"><h3>Where the fights happen (kills, by killer position)</h3>
      <div class="seg" style="margin-bottom:8px">
        ${["early", "mid", "late"].map(p => `<button data-ph="${p}" class="${FM.phase === p ? "on" : ""}">${{early: "0-14 min", mid: "14-25", late: "25+"}[p]}</button>`).join("")}
        <span style="width:14px;display:inline-block"></span>
        ${["got", "lost"].map(p => `<button data-md="${p}" class="${FM.mode === p ? "on" : ""}">${{got: "Their kills", lost: "Kills against them"}[p]}</button>`).join("")}
      </div>
      <canvas id="fmap" width="520" height="520"></canvas><div class="ev" id="fmapNote"></div>
    </div></div></div>`;
  $("#mBodyMacro").querySelectorAll("[data-ph]").forEach(b => b.onclick = () => { FM.phase = b.dataset.ph; loadMacro(); });
  $("#mBodyMacro").querySelectorAll("[data-md]").forEach(b => b.onclick = () => { FM.mode = b.dataset.md; loadMacro(); });
  drawFight(await api(`/api/fightmap?team=${encodeURIComponent(t)}&phase=${FM.phase}`));
}
function drawFight(f) {
  const c = $("#fmap"), x = c.getContext("2d"), S = 520, n = f.bins, w = S / n, grid = f[FM.mode];
  x.clearRect(0, 0, S, S);
  const max = Math.max(1, ...grid.flat());
  for (let by = 0; by < n; by++) for (let bx = 0; bx < n; bx++) {
    const v = grid[by][bx]; if (!v) continue;
    x.fillStyle = (FM.mode === "got" ? "rgba(0,169,224," : "rgba(239,91,91,") + (0.12 + 0.85 * v / max) + ")";
    x.fillRect(bx * w, S - (by + 1) * w, w - 1, w - 1);
  }
  // original schematic (no game art): lanes, river, bases
  x.strokeStyle = "rgba(142,162,184,.35)"; x.lineWidth = 2; x.setLineDash([]);
  x.beginPath(); x.moveTo(S * .06, S * .94); x.lineTo(S * .06, S * .06); x.lineTo(S * .94, S * .06 - 0 + 0); x.stroke();
  x.beginPath(); x.moveTo(S * .06, S * .94); x.lineTo(S * .94, S * .94); x.lineTo(S * .94, S * .06); x.stroke();
  x.beginPath(); x.moveTo(S * .06, S * .94); x.lineTo(S * .94, S * .06); x.stroke();
  x.setLineDash([6, 6]); x.beginPath(); x.moveTo(S * .06, S * .06); x.lineTo(S * .94, S * .94); x.stroke(); x.setLineDash([]);
  x.fillStyle = "rgba(59,139,255,.5)"; x.fillRect(0, S - 26, 26, 26); x.fillStyle = "rgba(239,91,91,.5)"; x.fillRect(S - 26, 0, 26, 26);
  x.fillStyle = "#8ea2b8"; x.font = "11px system-ui"; x.fillText("blue base", 30, S - 8); x.fillText("red base", S - 78, 18); x.fillText("top", 8, 40); x.fillText("bot", S - 28, S - 8);
  $("#fmapNote").textContent = `${f.kills} kills for / ${f.deaths} against across ${f.games} games (${f.phase}). Heat = share of the busiest cell. Positions are the killer's at the moment of the kill.`;
}

/* ---------- Fearless draft room ---------- */
const S = {games: [], cur: null};
const newGame = () => ({actions: [], done: false});
const ORDER = () => MODEL.order, KIND = () => MODEL.kind;
function resetSeries() { S.games = [newGame()]; S.cur = 0; render(); }
const usFirst = () => $("#dFirst").value === "us";
const whoAt = i => (ORDER()[i] === "F") === usFirst() ? "us" : "opp";
const G = () => S.games[S.cur];
const locked = () => S.games.slice(0, S.cur).flatMap(g => g.actions.filter(a => a.kind === "pick").map(a => a.champ));
const picked = (who, g = G()) => g.actions.filter(a => a.kind === "pick" && a.who === who).map(a => a.champ);

async function render() {
  const g = G(), turn = g.actions.length;
  $("#gTabs").innerHTML = S.games.map((x, i) => `<span class="gtab ${i === S.cur ? "on" : ""}" data-i="${i}">Game ${i + 1}${x.done ? " &#10003;" : ""}</span>`).join("")
    + (S.games.length < 5 && S.games.at(-1).done ? '<span class="gtab" data-i="new">+ Game ' + (S.games.length + 1) + '</span>' : "");
  document.querySelectorAll(".gtab").forEach(t => t.onclick = () => {
    if (t.dataset.i === "new") { S.games.push(newGame()); S.cur = S.games.length - 1; } else S.cur = +t.dataset.i; render(); });
  const slots = [];
  for (let i = 0; i < 20; i++) {
    const a = g.actions[i], w = whoAt(i), k = KIND()[i];
    slots.push(`<div class="slot ${w} ${k} ${a ? "filled" : ""} ${i === turn && !g.done ? "cur" : ""}">${a ? `<div>${bd(a.champ)}<span>${a.champ}</span><small>${w === "us" ? "us" : "opp"} ${k}</small></div>` : `<small>${i + 1}. ${w === "us" ? "us" : "opp"} ${k}</small>`}</div>`);
  }
  $("#slots").innerHTML = slots.join("");
  $("#turnLbl").textContent = g.done ? "locked into the Fearless pool" : turn >= 20 ? "draft complete" : `turn ${turn + 1}/20 - ${whoAt(turn) === "us" ? "OUR" : "OPPONENT"} ${KIND()[turn]}`;
  $("#finish").hidden = !(turn >= 20 && !g.done);
  const lk = new Set(locked()), taken = new Set(g.actions.map(a => a.champ)), q = $("#filter").value.toLowerCase();
  $("#pool").innerHTML = CHAMPS.filter(c => c.toLowerCase().includes(q)).map(c =>
    `<button data-c="${c}" class="${lk.has(c) ? "lock" : ""}" ${lk.has(c) || taken.has(c) || turn >= 20 || g.done ? "disabled" : ""}>${bd(c)}${c}</button>`).join("");
  document.querySelectorAll("#pool button").forEach(b => b.onclick = () => apply(b.dataset.c));
  const lkG = S.games.slice(0, S.cur).map((x, i) => `<div><b>Game ${i + 1}</b> us: ${picked("us", x).join(", ")}<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;opp: ${picked("opp", x).join(", ")}</div>`);
  $("#locked").innerHTML = lkG.length ? lkG.join("") : "Nothing locked yet - Game 1.";
  await Promise.all([winprob(), suggest()]);
}

function apply(champ) {
  const g = G(), i = g.actions.length;
  g.actions.push({champ, kind: KIND()[i], who: whoAt(i)}); render();
}
$("#undo").onclick = () => { const g = G(); if (g.done) return; g.actions.pop(); render(); };
$("#finish").onclick = () => { G().done = true; render(); };
$("#filter").oninput = () => render();
$("#dReset").onclick = resetSeries;
["dUs", "dOpp", "dSide", "dFirst"].forEach(id => $("#" + id).onchange = () => resetSeries());

const state = () => ({us: $("#dUs").value, opp: $("#dOpp").value, us_side: $("#dSide").value, picks_us: picked("us"), picks_opp: picked("opp")});
async function winprob() {
  const r = await api("/api/winprob", state()), a = Math.round(r.us * 1000) / 10;
  $("#wpA").style.width = a + "%"; $("#wpA").textContent = a + "%"; $("#wpB").style.width = (100 - a) + "%"; $("#wpB").textContent = (100 - a).toFixed(1) + "%";
  $("#wpTitle").textContent = `Win chance - ${$("#dUs").selectedOptions[0].text} vs ${$("#dOpp").selectedOptions[0].text}`;
  const n = picked("us").length + picked("opp").length;
  const pc = await api("/api/pace", state());
  if (pc.us && pc.us.known + pc.opp.known) $("#paceNote").textContent = `Comp pace (avg game length of picked champions, shrunk to league ${pc.us.league} min): us ${pc.us.known ? pc.us.mean : "-"} min (${pc.us.known} champs) vs opp ${pc.opp.known ? pc.opp.mean : "-"} min (${pc.opp.known} champs). ${pc.us.known && pc.opp.known ? (pc.us.mean < pc.opp.mean - .4 ? "We lean earlier: press tempo before their late spikes." : pc.us.mean > pc.opp.mean + .4 ? "We lean later: protect the early game, trade for scaling objectives." : "Even pace.") : ""}`;
  else $("#paceNote").textContent = "";
  $("#wpNote").textContent = n < 10 ? `Based on team strength + ${n}/10 picks so far; draft contribution is small (see Method & limits).` : "Full draft locked in.";
}
async function suggest() {
  const g = G(), turn = g.actions.length; if (g.done || turn >= 20) { $("#sugs").innerHTML = '<span class="note">Draft finished.</span>'; return; }
  const mine = whoAt(turn) === "us", st = state();
  const body = {us: mine ? st.us : st.opp, opp: mine ? st.opp : st.us, us_side: mine ? st.us_side : (st.us_side === "blue" ? "red" : "blue"),
    locked: locked(), bans: g.actions.filter(a => a.kind === "ban").map(a => a.champ),
    picks_us: mine ? st.picks_us : st.picks_opp, picks_opp: mine ? st.picks_opp : st.picks_us, turn};
  const r = await api("/api/recommend", body);
  $("#sugTitle").textContent = mine ? `Our ${r.kind}: recommended` : `Expect from opponent (${r.kind})`;
  $("#sugs").innerHTML = r.suggestions.map(s => `<div class="sug" data-c="${s.champ}"><span class="d ${s.delta_pp >= 0 ? "pos" : "neg"}">${s.delta_pp >= 0 ? "+" : ""}${s.delta_pp}pp</span><b>${bd(s.champ)}${s.champ}</b>
    ${s.why.map(w => `<div class="ev">${w}</div>`).join("")}</div>`).join("") + `<div class="ev">${r.available} champions still available. pp = modelled shift in our win chance.</div>`;
  if (mine) document.querySelectorAll(".sug").forEach(e => e.onclick = () => apply(e.dataset.c));
}

/* ---------- Method ---------- */
function renderMethod() {
  const e = MODEL.eval, rows = Object.entries(e).filter(([k]) => k !== "split");
  $("#mBody").innerHTML = `
  <p><b>Data.</b> ${MODEL.games} League of Legends games (LCK, LEC, LTA/LCS; 2025-2026 seasons) from GRID event feeds, ${MODEL.champs} champions.
  Draft actions come from <code>team-picked-character</code> / <code>team-banned-character</code> events; every one of them was cross-checked against the game rosters.
  Every multi-game series in the data is Fearless: no champion is picked twice in a series (hard Fearless), so locked picks are removed from both teams' pools.</p>
  <p><b>Win model.</b> Logistic regression on: side, team strength difference (Elo, chronological) and which champions each side picked.
  Held-out check (${e.split}):</p>
  <table style="max-width:560px"><tr><th>Model</th><th class="n">Accuracy</th><th class="n">Log-loss</th></tr>
  ${rows.map(([k, v]) => `<tr><td>${k}</td><td class="n">${(v.acc * 100).toFixed(1)}%</td><td class="n">${v.logloss}</td></tr>`).join("")}</table>
  <p class="warn">Honest read: team strength carries almost all the signal. Champion picks add only a small, noisy edge on ~1,500 games - so the "pp" shifts shown in the Draft Room are directional hints,
  not forecasts. The evidence strings (pick rate, n, wins) are the dependable part; use them first.</p>
  <p><b>Suggestions.</b> Bans rank champions by how likely the opponent is to take them from their remaining Fearless pool, weighted by the modelled swing.
  Picks combine the modelled swing with our own comfort (how often we play it) and flag contested champions.</p>
  <p><b>Macro layer.</b> Objective, tower, turret-plate and kill events with game-clock time (clock = running intervals between GRID start/stop events, pauses excluded). The feed has no jungle-camp events, so "jungle pathing" is limited to the scuttle-crab side/timing and objective contest timing; kill maps use the killer's position. Comp pace uses each champion's average game length, shrunk toward the league mean.</p><p><b>Not covered.</b> Player roles, wards, camp-level jungle routes and patch-specific balance are not modelled. Series that did not parse cleanly were skipped, not guessed.</p>`;
}

/* ---------- init ---------- */
(async function () {
  [TEAMS, CHAMPS, MODEL] = await Promise.all([api("/api/teams"), api("/api/champs"), api("/api/model")]);
  const opts = TEAMS.map(t => `<option value="${t.id}">${t.name} (${t.games}g, last ${t.last})</option>`).join("");
  ["sTeam", "mTeam", "dUs", "dOpp"].forEach(id => $("#" + id).innerHTML = opts);
  const c9 = TEAMS.find(t => /cloud9/i.test(t.name));
  const others = TEAMS.filter(t => !c9 || t.id !== c9.id);
  if (c9) { $("#dUs").value = c9.id; $("#dOpp").value = others[0].id; $("#sTeam").value = others[0].id; $("#mTeam").value = others[0].id; }
  $("#sTeam").onchange = loadScout; $("#mTeam").onchange = loadMacro;
  $("#hdrinfo").textContent = `${MODEL.games} games - ${MODEL.champs} champions - data: GRID (local copy)`;
  renderMethod(); loadScout(); loadMacro(); resetSeries();
})();
