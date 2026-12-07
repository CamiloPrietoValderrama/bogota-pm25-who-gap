// 01_download_rmcab.js — download hourly PM2.5 / PM10 from the RMCAB Envista portal.
//
// The RMCAB portal (http://rmcab.ambientebogota.gov.co) has no documented public API and
// is not reachable from many cloud networks, so the download is run from a normal browser
// session. HOW TO RUN:
//   1. Open http://rmcab.ambientebogota.gov.co/Report/stationreport in Chrome and wait
//      until the station list has loaded (the page defines `window.all_stations`).
//   2. Open the developer console (Cmd/Ctrl+Shift+J), paste this file and press Enter.
//   3. When it finishes, two CSV files are downloaded (wide format, one column per station).
//      Save them in data/raw/rmcab/.
//
// Notes on the API (observed behaviour, December 2026):
//   * Endpoint: /report/GetMonitorReportNewAsync, ReportType=Average, 60-min timebase.
//   * Dates are .NET ticks of LOCAL time written as if it were UTC; hours are labelled
//     by their END (01:00 … 24:00). One request per month (a full year times out).
//   * Monitor keys are "S_<stationId>_<channelId>", taken from window.all_stations.

const POLLUTANTS = ["PM2.5", "PM10"];
const YEARS = [2019, 2020, 2021, 2022, 2023, 2024, 2025];
const ticks = ms => (BigInt(ms) * 10000n + 621355968000000000n).toString();
const sleep = ms => new Promise(r => setTimeout(r, ms));

function monitorsFor(pollutant) {
  const out = [];
  for (const s of window.all_stations) {
    for (const m of (s.monitors || [])) {
      const name = (m.Name || m.name || "").replace(/\s/g, "").toUpperCase();
      if (name === pollutant.replace(/\s/g, "").toUpperCase())
        out.push({ station: s.name || s.Name, key: `S_${s.StationId ?? s.stationId ?? s.id}_${m.ChannelId ?? m.channelId ?? m.id}`,
                   label: m.Name || m.name, stationId: s.StationId ?? s.stationId ?? s.id });
    }
  }
  return out;
}

async function fetchMonth(mons, y, m) {
  const p = new URLSearchParams();
  mons.forEach(x => p.append("ListStationId", x.stationId));
  mons.forEach(x => p.append("MonitorKeys", x.key));
  mons.forEach(x => p.append("ListMonitorNames", x.label));
  p.set("ReportType", "Average");
  p.set("FDate", ticks(Date.UTC(y, m, 1, 1)));       // first hour-ending of the month
  p.set("TDate", ticks(Date.UTC(y, m + 1, 1, 0)));   // 24:00 of the last day
  p.append("TB", "60"); p.set("ToTB", "60");
  p.set("take", "1000"); p.set("pageSize", "1000");
  for (let attempt = 1; attempt <= 4; attempt++) {
    const r = await fetch("/report/GetMonitorReportNewAsync?" + p.toString(), { credentials: "include" });
    const txt = await r.text();
    if (txt.trim().startsWith("{")) return JSON.parse(txt);
    console.warn(`retry ${y}-${m + 1} (${attempt})`); await sleep(5000 * attempt);
  }
  throw new Error(`failed ${y}-${m + 1}`);
}

(async () => {
  for (const pol of POLLUTANTS) {
    const mons = monitorsFor(pol);
    const rows = [];
    for (const y of YEARS) for (let m = 0; m < 12; m++) {
      const j = await fetchMonth(mons, y, m);
      const data = j.Data || j.data || [];
      for (const rec of data) rows.push(rec);
      console.log(pol, y, m + 1, data.length);
    }
    // Records carry the timestamp label and one value per monitor key; write wide CSV.
    const cols = mons.map(x => x.station);
    const head = ["fecha_hora", ...cols].map(c => `"${c}"`).join(",");
    const lines = rows.map(r => [r.datetime ?? r.DateTime ?? r.date, ...mons.map(x => r[x.key] ?? "")].join(","));
    const blob = new Blob([head + "\n" + lines.join("\n")], { type: "text/csv" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `RMCAB_${pol.replace(".", "")}_horario_${YEARS[0]}-${YEARS.at(-1)}.csv`;
    a.click(); await sleep(2000);
  }
})();
