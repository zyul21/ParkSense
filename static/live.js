// Live clock and live parking map. The forecast stays in app.js.
(() => {
  const $ = (id) => document.getElementById(id);
  const ZONE = "Asia/Kuala_Lumpur", CHECK_EVERY = 2000;
  const NAMES = { free: "Available", occupied: "Occupied", reserved: "Reserved", unknown: "No data yet" };
  const ACTIONS = {
    free: [["enter", "Car enters"], ["reserve", "Reserve"]],
    occupied: [["leave", "Car leaves"]],
    reserved: [["enter", "Car enters"], ["release", "Cancel reservation"]],
    unknown: [["enter", "Car enters"], ["leave", "Mark as free"]],
  };
  const timeFormat = new Intl.DateTimeFormat("en-GB", { timeZone: ZONE, hour: "numeric", minute: "2-digit", second: "2-digit", hour12: true });
  const dateFormat = new Intl.DateTimeFormat("en-GB", { timeZone: ZONE, weekday: "short", day: "numeric", month: "short", year: "numeric" });

  let clockOffset = 0;      // corrects a phone or laptop whose own clock is wrong
  let layout = null, spaces = {}, places = {}, level = null, picked = null;
  let version = null, lastUpdate = null, offline = false, timer = null, checking = false;

  const now = () => new Date(Date.now() + clockOffset);

  // ---------- Clock ----------
  function tick() {
    $("clock-time").textContent = timeFormat.format(now());
    $("clock-date").textContent = dateFormat.format(now());
    showStatus();
    setTimeout(tick, 1000 - (now().getTime() % 1000));
  }

  function showStatus() {
    $("live-view").classList.toggle("offline", offline);
    if (!lastUpdate) $("live-status").textContent = offline ? "Cannot connect. Trying again." : "Connecting";
    else if (offline) $("live-status").textContent = `Connection lost. Showing spaces from ${timeFormat.format(lastUpdate)}.`;
    else $("live-status").textContent = "Live, updates automatically";
  }

  // ---------- Views ----------
  function showView() {
    const forecast = location.hash === "#forecast";
    $("forecast-view").hidden = !forecast;
    $("live-view").hidden = forecast;
    document.querySelectorAll("nav a").forEach((a) => {
      if (a.hash === (forecast ? "#forecast" : "#live")) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
  }

  // ---------- Map ----------
  const element = (tag, className, text) => {
    const e = document.createElement(tag);
    if (className) e.className = className;
    if (text) e.textContent = text;
    return e;
  };
  const idsOn = (levelId) => Object.keys(places).filter((id) => places[id].level === levelId);

  function readLayout() {
    const perRow = layout.spaces_per_row;
    $("map").style.setProperty("--per-row", perRow);
    for (const l of layout.levels) l.zones.forEach((zone, z) => {
      for (let n = 1; n <= perRow * 2; n++) {
        const lower = n > perRow, column = lower ? n - perRow : n;
        places[`${zone}${String(n).padStart(2, "0")}`] = {
          level: l.id, zone, lower, column,
          toLift: Math.abs(z - l.zones.indexOf(l.lift_zone)) * 4 + perRow - column,  // lift is at the right
        };
      }
    });
    $("levels").replaceChildren(...layout.levels.map((l) => {
      const b = element("button");
      b.type = "button";
      b.dataset.level = l.id;
      b.addEventListener("click", () => { closePicked(); openLevel(l.id); });
      return b;
    }));
    $("demo-note").hidden = layout.mode !== "demo";
    openLevel(layout.levels[0].id);
  }

  function openLevel(id) {
    level = id;
    const l = layout.levels.find((x) => x.id === id);
    $("map").replaceChildren(...l.zones.map((zone) => {
      const section = element("section", "zone");
      const rows = [element("div", "row"), element("div", "row")];
      for (const space of idsOn(id).filter((s) => places[s].zone === zone)) {
        const slot = element("button", "slot", space);
        slot.type = "button";
        slot.id = `slot-${space}`;
        slot.addEventListener("click", () => pick(space));
        rows[places[space].lower ? 1 : 0].append(slot);
      }
      const lane = element("div", "lane");
      lane.append(element("span", "", "Entrance \u2192"));
      if (zone === l.lift_zone) lane.append(element("span", "lift", "Lift"));
      section.append(element("h2", "", `Zone ${zone}`), rows[0], lane, rows[1]);
      return section;
    }));
    paint();
  }

  function paint(changed = []) {
    const count = (ids, status) => ids.filter((id) => spaces[id] === status).length;
    const all = Object.keys(places);
    if (version !== null) for (const s of ["free", "occupied", "reserved"]) $(`n-${s}`).textContent = count(all, s);
    for (const b of $("levels").children) {
      b.textContent = `Level ${b.dataset.level}: ${count(idsOn(b.dataset.level), "free")} free`;
      b.setAttribute("aria-pressed", b.dataset.level === level);
    }
    for (const id of idsOn(level)) {
      const slot = $(`slot-${id}`), status = spaces[id] || "unknown";
      slot.className = `slot ${status}`;
      slot.setAttribute("aria-label", `${id}, ${NAMES[status]}`);
      slot.setAttribute("aria-pressed", id === picked);
      if (changed.includes(id)) {
        void slot.offsetWidth;  // restarts the animation
        slot.classList.add("changed");
      }
    }
    $("find").disabled = !count(idsOn(level), "free");
    if (picked) describe();
  }

  // ---------- Space details ----------
  function describe() {
    const p = places[picked], status = spaces[picked] || "unknown";
    const title = `${picked}: ${NAMES[status]}`;
    if ($("picked-title").textContent === title) return;
    $("picked-title").textContent = title;
    $("picked-place").textContent = `Level ${p.level}, Zone ${p.zone}, ${p.lower ? "lower" : "upper"} row, space ${p.column} from the entrance side.`;
    $("picked-error").textContent = "";
    $("picked-actions").replaceChildren(...(layout.controls ? ACTIONS[status] : []).map(([event, text]) => {
      const b = element("button", "", text);
      b.type = "button";
      b.addEventListener("click", () => send(picked, event));
      return b;
    }));
  }
  function pick(id) {
    picked = id;
    $("picked").hidden = false;
    paint();
  }
  function closePicked() {
    picked = null;
    $("picked").hidden = true;
    $("picked-title").textContent = "";
    if (level) paint();
  }
  function findNearest() {
    const free = idsOn(level).filter((id) => spaces[id] === "free");
    if (!free.length) return;
    pick(free.reduce((a, b) => (places[b].toLift < places[a].toLift ? b : a)));
    $(`slot-${picked}`).scrollIntoView({ block: "center" });
  }

  async function send(id, event) {
    let message = "";
    try {
      const reply = await fetch(`/api/spaces/${id}`, {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ event }),
      });
      if (!reply.ok) message = (await reply.json()).error;
    } catch { message = "No connection. The change was not saved."; }
    await check();
    if (picked === id) $("picked-error").textContent = message;
  }

  // ---------- Updates ----------
  async function check() {
    if (checking) return;
    checking = true;
    clearTimeout(timer);
    try {
      if (!layout) {
        const reply = await fetch("/api/layout");
        if (!reply.ok) throw new Error();
        layout = await reply.json();
        readLayout();
      }
      const sent = Date.now();
      const reply = await fetch(`/api/live${version === null ? "" : `?since=${version}`}`, { signal: AbortSignal.timeout(8000) });
      if (!reply.ok) throw new Error();
      const data = await reply.json();
      clockOffset = data.server_time - (sent + Date.now()) / 2;
      if (data.spaces) {
        const changed = version === null ? [] : Object.keys(data.spaces).filter((id) => spaces[id] !== data.spaces[id]);
        spaces = data.spaces;
        version = data.version;
        paint(changed);
      }
      lastUpdate = now();
      offline = false;
    } catch { offline = true; }
    checking = false;
    showStatus();
    if (!document.hidden) timer = setTimeout(check, CHECK_EVERY);
  }

  addEventListener("hashchange", showView);
  document.addEventListener("visibilitychange", () => (document.hidden ? clearTimeout(timer) : check()));
  $("find").addEventListener("click", findNearest);
  $("picked-close").addEventListener("click", closePicked);
  showView();
  tick();
  check();
})();
