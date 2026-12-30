// Page views, counted by the server from its logs (tools/visits.py writes /_stats/site.json every
// hour). This script only reads that file from the site itself: it sends nothing, and sets nothing.
// Where the file is missing, on a local build or a copy of the site elsewhere, nothing is shown.
const DAYS = 180;  // the longest period shown; shorter while there are fewer days
const SVG = "http://www.w3.org/2000/svg";

const response = await fetch("/_stats/site.json").catch(() => null);
const data = response?.ok ? await response.json().catch(() => null) : null;
if (data && typeof data === "object") show(data);

function show(data) {
  // The file's newest day is today (UTC) so far. A chart draws complete days only, or its line would end low
  // every morning: from the first day counted, or the last DAYS days, to yesterday. A total adds today.
  const today = new Date().toISOString().slice(0, 10);
  const complete = Object.values(data).flat().map(([day]) => day).filter((day) => day < today).sort();
  const last = complete.at(-1);
  if (!last) return;
  const length = Math.min(DAYS, (Date.parse(last) - Date.parse(complete[0])) / 864e5 + 1);
  const days = Array.from({ length }, (_, k) => isoDay(last, k - length + 1));
  const period = length < DAYS ? `since ${longDate(days[0])}` : `in the last ${DAYS} days`;
  const sum = (values) => values.reduce((a, b) => a + b, 0);
  const series = (page) => {
    const counts = new Map(data[page] ?? []);
    return days.map((day) => counts.get(day) ?? 0);
  };
  const soFar = (page) => sum((data[page] ?? []).filter(([day]) => day > last).map(([, count]) => count));
  const number = (count) => count.toLocaleString("en");

  for (const mount of document.querySelectorAll("[data-readers]")) {
    const values = series(mount.dataset.readers), views = sum(values) + soFar(mount.dataset.readers);
    if (!views) continue;
    mount.append(spark(values, 120, 22), ` ${number(views)} page views ${period} · `,
      Object.assign(document.createElement("a"), { href: "/stats/", textContent: "Statistics" }));
    mount.hidden = false;
  }

  const stats = document.querySelector("[data-stats]");
  if (!stats) return;
  const json = (id) => JSON.parse(document.getElementById(id).textContent);
  const titles = json("site-titles");
  const rows = json("site-pages").map((page, k) => {
    const values = series(page);
    return { page, title: titles[k], values, views: sum(values) + soFar(page) };
  });
  const total = days.map((_, d) => sum(rows.map((row) => row.values[d])));
  const views = sum(rows.map((row) => row.views)), now = views - sum(total);
  stats.querySelector(".stats-empty").hidden = true;
  const figure = stats.querySelector(".stats-total");
  figure.querySelector(".spark-wide").append(spark(total, 600, 90));
  figure.querySelector("figcaption").textContent =
    `${number(views)} page views on the whole site ${period}${now ? `, ${number(now)} of them today so far` : ""}.`;
  figure.hidden = false;
  const body = stats.querySelector("tbody");
  for (const row of rows.sort((a, b) => b.views - a.views)) {
    const tr = body.insertRow();
    tr.insertCell().append(Object.assign(document.createElement("a"), { href: row.page, textContent: row.title }));
    tr.insertCell().append(spark(row.values, 120, 22));
    tr.insertCell().textContent = number(row.views);
  }
  stats.querySelector(".stats-pages").hidden = false;
}

function isoDay(day, offset) {
  const date = new Date(`${day}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + offset);
  return date.toISOString().slice(0, 10);
}

function longDate(day) {
  return new Date(day).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}

// A line over the days, with the area under it shaded; scaled to its own highest day.
function spark(values, width, height) {
  const top = Math.max(...values, 1);
  const x = (k) => ((k / Math.max(1, values.length - 1)) * width).toFixed(1);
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
