// Page views, counted by the server from its logs (tools/visits.py writes /_stats/site.json every
// night). This script only reads that file from the site itself: it sends nothing, and sets nothing.
// Where the file is missing, on a local build or a copy of the site elsewhere, nothing is shown.
const DAYS = 180;
const SVG = "http://www.w3.org/2000/svg";

const response = await fetch("/_stats/site.json").catch(() => null);
const data = response?.ok ? await response.json().catch(() => null) : null;
if (data && typeof data === "object") show(data);

function show(data) {
  // The last day in the file is the newest complete day; count back DAYS days from it.
  const last = Object.values(data).flat().map(([day]) => day).sort().at(-1);
  if (!last) return;
  const days = Array.from({ length: DAYS }, (_, k) => isoDay(last, k - DAYS + 1));
  const series = (page) => {
    const counts = new Map(data[page] ?? []);
    return days.map((day) => counts.get(day) ?? 0);
  };
  const sum = (values) => values.reduce((a, b) => a + b, 0);

  for (const mount of document.querySelectorAll("[data-readers]")) {
    const values = series(mount.dataset.readers);
    if (!sum(values)) continue;
    mount.append(spark(values, 120, 22), ` ${sum(values).toLocaleString("en")} page views in the last ${DAYS} days · `,
      Object.assign(document.createElement("a"), { href: "/stats/", textContent: "Statistics" }));
    mount.hidden = false;
  }

  const stats = document.querySelector("[data-stats]");
  if (!stats) return;
  const json = (id) => JSON.parse(document.getElementById(id).textContent);
  const titles = json("site-titles");
  const rows = json("site-pages").map((page, k) => ({ page, title: titles[k], values: series(page) }));
  const total = days.map((_, d) => sum(rows.map((row) => row.values[d])));
  stats.querySelector(".stats-empty").hidden = true;
  const figure = stats.querySelector(".stats-total");
  figure.querySelector(".spark-wide").append(spark(total, 600, 90));
  figure.querySelector("figcaption").textContent =
    `${sum(total).toLocaleString("en")} page views on the whole site, ${days[0]} to ${last}.`;
  figure.hidden = false;
  const body = stats.querySelector("tbody");
  for (const row of rows.sort((a, b) => sum(b.values) - sum(a.values))) {
    const tr = body.insertRow();
    tr.insertCell().append(Object.assign(document.createElement("a"), { href: row.page, textContent: row.title }));
    tr.insertCell().append(spark(row.values, 120, 22));
    tr.insertCell().textContent = sum(row.values).toLocaleString("en");
  }
  stats.querySelector(".stats-pages").hidden = false;
}

function isoDay(day, offset) {
  const date = new Date(`${day}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + offset);
  return date.toISOString().slice(0, 10);
}

// A line over the days, with the area under it shaded; scaled to its own highest day.
function spark(values, width, height) {
  const top = Math.max(...values, 1);
  const x = (k) => ((k / (values.length - 1)) * width).toFixed(1);
  const y = (v) => (height - 1 - (v / top) * (height - 2)).toFixed(1);
  const line = values.map((v, k) => `${x(k)},${y(v)}`).join(" ");
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("class", "spark");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", `Page views per day over the last ${values.length} days, at most ${top} a day`);
  svg.innerHTML = `<polygon points="0,${height} ${line} ${width},${height}"/><polyline points="${line}"/>`;
  return svg;
}
