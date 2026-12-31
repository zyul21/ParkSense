const $ = (id) => document.getElementById(id);
const dateBox = $("date"), hourBox = $("hour");
let latest = 0;

// Start with today in Kuala Lumpur, kept inside the dates the calendar covers
const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kuala_Lumpur" }).format(new Date());
dateBox.value = today < dateBox.min ? dateBox.min : today > dateBox.max ? dateBox.max : today;
hourBox.value = "14.0";

function showError(message) {
  $("error").textContent = message;
  $("error").hidden = false;
  $("result").hidden = true;
}

function drawDay(data) {
  $("chart").replaceChildren(...data.slots.filter((s) => s.hour % 1 === 0).map((s) => {
    const bay = document.createElement("button");
    bay.type = "button";
    bay.className = "bay";
    bay.setAttribute("aria-pressed", s.hour === Math.floor(data.chosen.hour));
    bay.setAttribute("aria-label", `${s.label}: ${s.free.toLocaleString()} spaces free, ${s.level}`);
    const space = document.createElement("span"), car = document.createElement("span"), hour = document.createElement("span");
    space.className = "space";
    car.className = `car ${s.level}`;
    car.style.height = `${Math.max(2, 100 * (1 - s.free / data.capacity))}%`;
    hour.className = "hour";
    hour.textContent = s.hour > 12 ? s.hour - 12 : s.hour;
    space.append(car);
    bay.append(space, hour);
    bay.addEventListener("click", () => { hourBox.value = s.hour.toFixed(1); update(); });
    return bay;
  }));
}

async function update() {
  const request = ++latest;
  if (!dateBox.value) return showError("Choose a date.");
  let data;
  try {
    const reply = await fetch(`/api/predict?date=${dateBox.value}&hour=${hourBox.value}`);
    data = await reply.json();
  } catch {
    if (request === latest) showError("No connection. Check your internet and try again.");
    return;
  }
  if (request !== latest) return;  // a newer choice was made while waiting
  if (data.error) return showError(data.error);

  const nice = new Date(`${data.date}T00:00`).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });
  $("when").textContent = `${nice}, ${data.chosen.label}${data.holiday ? ` (${data.holiday})` : ""}`;
  $("free").textContent = data.chosen.free.toLocaleString();
  $("level").textContent = data.chosen.level;
  document.querySelector(".sign").dataset.level = data.chosen.level;
  $("best").textContent = data.best.hour === data.chosen.hour
    ? "This is the best time to arrive that day."
    : `Best time to arrive: ${data.best.label}, with about ${data.best.free.toLocaleString()} spaces free.`;
  $("accuracy").textContent = ` In testing, forecasts were off by about ${data.typical_error} spaces on average.`;
  drawDay(data);
  $("error").hidden = true;
  $("result").hidden = false;
}

dateBox.addEventListener("change", update);
hourBox.addEventListener("change", update);
$("form").addEventListener("submit", (e) => e.preventDefault());
if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js");
update();
