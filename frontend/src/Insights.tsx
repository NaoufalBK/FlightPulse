import { useState } from "react";
import type { GoldReport } from "./types";

const count = new Intl.NumberFormat("en-US").format;
const day = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
const dateLabel = (date: string) => day.format(new Date(date));
const percent = (value: number | null) => value == null ? "—" : value.toFixed(1) + "%";
const minutes = (value: number | null) => value == null ? "—" : value.toFixed(1) + " min";

function DailyTraffic({ report }: { report: GoldReport }) {
  const { daily, metrics } = report;
  const [picked, setPicked] = useState(metrics.peak_date);
  const current = daily.find(row => row.date === picked) ?? daily[0];
  return <section className="daily-panel">
    <h2>Daily flights</h2>
    <p>Last airborne report by UTC date. Select a bar to inspect a day.</p>
    <div className="traffic-plot">
      {daily.map(row => <button key={row.date} aria-pressed={row.date === current.date}
        aria-label={dateLabel(row.date) + ", " + count(row.flights) + " flights"}
        title={row.date + " · " + count(row.flights)} onClick={() => setPicked(row.date)}>
        <span style={{ height: (100 * row.flights / metrics.peak_flights) + "%" }} />
      </button>)}
    </div>
    <div className="daily-axis"><span>{dateLabel(daily[0].date)}</span><span>{dateLabel(daily[daily.length - 1].date)}</span></div>
    <p className="day-readout" aria-live="polite">
      <strong>{dateLabel(current.date)}{current.date === metrics.peak_date && " · Peak"}</strong>
      <span>{count(current.flights)} flights</span>
      <span>{count(current.aircraft)} aircraft</span>
      {current.change_pct != null && <span>{current.change_pct > 0 && "+"}{percent(current.change_pct)} vs prior day</span>}
    </p>
    <details><summary>View daily flight counts</summary>
      <div className="table-scroll"><table>
        <thead><tr><th>Date (UTC)</th><th>Flights</th><th>Aircraft</th><th>Daily change</th></tr></thead>
        <tbody>{daily.map(row => <tr key={row.date}><td>{row.date}</td><td>{count(row.flights)}</td>
          <td>{count(row.aircraft)}</td><td>{percent(row.change_pct)}</td></tr>)}</tbody>
      </table></div>
    </details>
  </section>;
}

function Forecast({ forecast }: { forecast: GoldReport["forecast"] }) {
  if (!forecast) return <section><h2>Next-day outlook</h2><p>Forecasting needs 28 consecutive days of observations.</p></section>;
  const { ridge, weekly, ridge_mae, weekly_mae, backtest } = forecast;
  return <section className="outlook">
    <h2>Next-day outlook</h2>
    <p>Archive simulation for {forecast.date} · flights</p>
    <table>
      <thead><tr><th>Method</th><th>Estimate</th><th>MAE</th></tr></thead>
      <tbody>
        <tr><td>Ridge regression</td><td>{count(ridge)}</td><td>{count(ridge_mae)}</td></tr>
        <tr><td>Prior week</td><td>{count(weekly)}</td><td>{count(weekly_mae)}</td></tr>
      </tbody>
    </table>
    <p>{ridge_mae === weekly_mae ? "Both methods tied" : (ridge_mae < weekly_mae ? "Ridge regression" : "The same weekday last week") + " had lower mean absolute error"} over {backtest.length} daily forecasts. This short backtest covers one month.</p>
    <details><summary>Compare forecasts with actuals</summary>
      <div className="table-scroll"><table>
        <thead><tr><th>Date</th><th>Actual</th><th>Ridge</th><th>Prior week</th></tr></thead>
        <tbody>{backtest.map(row => <tr key={row.date}><td>{dateLabel(row.date)}</td><td>{count(row.actual)}</td>
          <td>{count(row.ridge)}</td><td>{count(row.weekly)}</td></tr>)}</tbody>
      </table></div>
    </details>
  </section>;
}

export default function Insights({ report, openAirport }: {
  report: GoldReport;
  openAirport: (airport: string) => void;
}) {
  const { metrics: m, airports, routes } = report;
  return <div className="insights">
    <dl className="network-totals">
      <div><dt>Archived flights</dt><dd>{count(m.flights)}</dd></div>
      <div><dt>Distinct aircraft</dt><dd>{count(m.aircraft)}</dd></div>
      <div><dt>Flights per day</dt><dd>{count(m.daily_average)}</dd></div>
      <div><dt>Median duration</dt><dd>{minutes(m.median_minutes)}</dd></div>
      <div><dt>90th percentile</dt><dd>{minutes(m.p90_minutes)}</dd></div>
    </dl>
    <div className="insight-columns">
      <DailyTraffic report={report} />
      <Forecast forecast={report.forecast} />
    </div>
    <div className="insight-columns rankings">
      <section>
        <h2>Airport activity</h2>
        <p>{count(m.movements)} recorded movements at {count(m.airports)} airports. Net is arrivals minus departures. Select a code to search flights.</p>
        <div className="table-scroll"><table>
          <thead><tr><th>Airport</th><th>Arrivals</th><th>Departures</th><th>Net</th><th>Total</th></tr></thead>
          <tbody>{airports.map(a => <tr key={a.airport}>
            <td><button className="record-button" onClick={() => openAirport(a.airport)}>{a.airport}</button></td>
            <td>{count(a.arrivals)}</td><td>{count(a.departures)}</td><td>{count(a.net_arrivals)}</td>
            <td><strong>{count(a.movements)}</strong></td></tr>)}</tbody>
        </table></div>
      </section>
      <section>
        <h2>Top routes</h2>
        <p>{count(m.routes)} directional routes. {routes.length > 0 && <>The top {routes.length} account for {percent(m.top10_route_pct)} of flights between identified, distinct airports.</>}</p>
        <div className="table-scroll"><table>
          <thead><tr><th>From → To</th><th>Flights</th></tr></thead>
          <tbody>{routes.map(r => <tr key={r.origin + r.destination}>
            <td>{r.origin} → {r.destination}</td><td>{count(r.flights)}</td></tr>)}</tbody>
        </table></div>
      </section>
    </div>
    <section className="coverage">
      <h2>Coverage and interpretation</h2>
      <p>{count(m.routed_flights)} flights ({percent(m.route_coverage_pct)}) qualify for route analysis. {count(m.missing_endpoint)} lack a usable endpoint and {count(m.same_airport)} start and end at the same airport. Each known endpoint counts toward airport activity.</p>
      <p>Estimated airports and {count(m.valid_durations)} positive first-to-last report intervals describe observed traffic. Passenger demand, revenue and schedule delays are unavailable.</p>
    </section>
  </div>;
}
